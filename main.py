import re
import time
import threading
import sys
import signal
import logging
from telethon import TelegramClient, events
import MetaTrader5 as mt5

# Logging sozlamalari
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('trading_bot.log'),
        logging.StreamHandler()  # Konsolga ham chiqarish
    ]
)
logger = logging.getLogger(__name__)

# Telegram sozlamalari
api_id = 'YOUR_API_ID'
api_hash = 'YOUR_API_HASH'
channel = 'signal_provider_channel'  # Signal provayder kanal nomi yoki ID

# MT5 sozlamalari
account = 12345678  # MT5 login
password = 'your_password'
server = 'your_server'

# Symbol va boshqa parametrlar
symbol = "XAUUSD"
drawdown_pips = 10
tp_pips = 50
lot = 0.01
deviation = 50  # Points

# Global o'zgaruvchilar va lock
state_lock = threading.Lock()
current_direction = None
original_entry = None
current_sl = None

# Signal handler (toza yopilish uchun)
def signal_handler(sig, frame):
    logger.info("Received shutdown signal, closing MT5...")
    mt5.shutdown()
    logger.info("MT5 shutdown completed")
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

# MT5 ni ishga tushirish va tekshirish
if not mt5.initialize(login=account, server=server, password=password):
    logger.error("MT5 initialize failed")
    mt5.shutdown()
    sys.exit(1)

# Symbol ni tanlash va tekshirish
if not mt5.symbol_select(symbol, True):
    logger.error(f"Failed to select symbol {symbol}")
    mt5.shutdown()
    sys.exit(1)

# Symbol ma'lumotlarini olish
symbol_info = mt5.symbol_info(symbol)
if symbol_info is None:
    logger.error(f"Failed to get symbol info for {symbol}")
    mt5.shutdown()
    sys.exit(1)

# Trade mode tekshirish
if symbol_info.trade_mode != mt5.SYMBOL_TRADE_MODE_FULL:
    logger.warning(f"Trade mode for {symbol} is not full: {symbol_info.trade_mode}")

# Pip size va distances ni dinamik olish
point = symbol_info.point
# Pip size ni aniqroq hisoblang (XAUUSD uchun odatda 0.01, lekin umumiy holda)
if symbol_info.digits in [3, 5]:  # JPY yoki 5-xonali brokerlar
    pip_size = point * 10
else:
    pip_size = point
drawdown_distance = drawdown_pips * pip_size
tp_distance = tp_pips * pip_size

# Lot validatsiyasi
min_lot = symbol_info.volume_min
max_lot = symbol_info.volume_max
step = symbol_info.volume_step
if lot < min_lot:
    lot = min_lot
elif lot > max_lot:
    lot = max_lot
lot = round(lot / step) * step
logger.info(f"Adjusted lot size: {lot}")

# Filling mode
fill_mode = symbol_info.filling_mode

# Telegram client
client = TelegramClient('session', api_id, api_hash)

@client.on(events.NewMessage(chats=channel))
async def handler(event):
    global current_direction, original_entry, current_sl
    try:
        message = event.message.text.lower()
        
        if 'xauusd' not in message and 'xau' not in message:
            return
        
        # Avval update/move ni tekshiramiz
        if 'move' in message or 'update' in message:
            sl_match = re.search(r'(?:sl|stop\s*loss|stoploss)\s*[:=]?\s*(\d+\.?\d*)', message, re.IGNORECASE)
            if not sl_match:
                logger.warning("Update message without SL")
                return
            new_sl = float(sl_match.group(1))
            
            positions = mt5.positions_get(symbol=symbol)
            if not positions:
                logger.info("No open positions to update")
                return
            
            with state_lock:
                for pos in positions:
                    request = {
                        "action": mt5.TRADE_ACTION_SLTP,
                        "position": pos.ticket,
                        "sl": new_sl,
                        "tp": pos.tp  # Mavjud TP ni o'zgartirmaslik
                    }
                    result = mt5.order_send(request)
                    logger.info(f"order_send result: retcode={result.retcode}, comment={getattr(result, 'comment', '')}, order={getattr(result, 'order', None)}, deal={getattr(result, 'deal', None)}")
                    if result.retcode != mt5.TRADE_RETCODE_DONE:
                        logger.error(f"SL update failed for {pos.ticket}: {result.retcode} - {result.comment}")
                    else:
                        logger.info(f"SL updated for {pos.ticket}")
                current_sl = new_sl
                logger.info(f"SL updated to {new_sl}")
            return
        
        # Yangi signal
        if 'buy' in message:
            direction = mt5.ORDER_TYPE_BUY
            direction_str = 'buy'
        elif 'sell' in message:
            direction = mt5.ORDER_TYPE_SELL
            direction_str = 'sell'
        else:
            return
        
        # SL parse
        sl_match = re.search(r'(?:sl|stop\s*loss|stoploss)\s*[:=]?\s*(\d+\.?\d*)', message, re.IGNORECASE)
        if not sl_match:
            logger.warning("SL not found in message")
            return
        sl = float(sl_match.group(1))
        
        # TP parse
        tp_match = re.search(r'(?:tp|take\s*profit|takeprofit)\s*[:=]?\s*(\d+\.?\d*)', message, re.IGNORECASE)
        tp = float(tp_match.group(1)) if tp_match else None
        
        # SL validatsiyasi
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            logger.error("Failed to get tick info")
            return
        price = tick.ask if direction == mt5.ORDER_TYPE_BUY else tick.bid
        if (direction == mt5.ORDER_TYPE_BUY and sl >= price) or (direction == mt5.ORDER_TYPE_SELL and sl <= price):
            logger.error(f"Invalid SL {sl} for {direction_str} at {price}")
            return
        
        # TP hisoblash va validatsiya
        tp_calc = tp if tp else (price + tp_distance if direction == mt5.ORDER_TYPE_BUY else price - tp_distance)
        if (direction == mt5.ORDER_TYPE_BUY and tp_calc <= price) or (direction == mt5.ORDER_TYPE_SELL and tp_calc >= price):
            logger.error(f"Invalid TP {tp_calc} for {direction_str} at {price}")
            return
        
        # Margin tekshirish
        account_info = mt5.account_info()
        if account_info is None:
            logger.error("Failed to get account info")
            return
        if account_info.leverage == 0:
            logger.error("Account leverage is 0, cannot calculate margin")
            return
        approx_margin = (lot * symbol_info.contract_size * price) / account_info.leverage
        if approx_margin > account_info.margin_free:
            logger.error("Not enough margin for order")
            return
        
        # Order jo'natishdan oldin order_check
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": lot,
            "type": direction,
            "price": price,
            "sl": sl,
            "tp": tp_calc,
            "deviation": deviation,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": fill_mode,
        }
        check = mt5.order_check(request)
        logger.info(f"Order check: retcode={check.retcode}, comment={getattr(check, 'comment', '')}")
        if check.retcode != mt5.TRADE_RETCODE_DONE:
            logger.error(f"Order check failed: {check.retcode} - {check.comment}")
            return
        
        # Order jo'natish
        result = mt5.order_send(request)
        logger.info(f"order_send result: retcode={result.retcode}, comment={getattr(result, 'comment', '')}, order={getattr(result, 'order', None)}, deal={getattr(result, 'deal', None)}")
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            logger.error(f"Order failed: {result.retcode} - {result.comment}")
            return
        
        with state_lock:
            current_direction = direction
            original_entry = price
            current_sl = sl
        logger.info(f"New trade opened: {direction_str} at {price}, SL {sl}, TP {tp_calc}")
    except Exception as e:
        logger.error(f"Handler error: {str(e)}")

def monitor_trades():
    while True:
        try:
            # Umumiy o'zgaruvchilarni lock ostida o'qib olamiz
            with state_lock:
                if original_entry is None:
                    time.sleep(1)
                    continue
                
                local_original_entry = original_entry
                local_current_direction = current_direction
                local_current_sl = current_sl

            # MT5 operatsiyalari lockdan tashqarida
            tick = mt5.symbol_info_tick(symbol)
            if tick is None:
                time.sleep(1)
                continue
            
            positions = mt5.positions_get(symbol=symbol) or []
            
            # Pozitsiyalar yo'q bo'lsa, holatni tozalaymiz
            if not positions:
                with state_lock:
                    if not mt5.positions_get(symbol=symbol):
                        original_entry = None
                        current_direction = None
                        current_sl = None
                time.sleep(1)
                continue

            num_positions = len(positions)
            
            if local_current_direction == mt5.ORDER_TYPE_BUY:
                worst_price = min(pos.price_open for pos in positions)
                drawdown = worst_price - tick.bid
            else:
                worst_price = max(pos.price_open for pos in positions)
                drawdown = tick.ask - worst_price
            
            expected_positions = int(drawdown / drawdown_distance) + 1
            
            if expected_positions > num_positions:
                price = tick.ask if local_current_direction == mt5.ORDER_TYPE_BUY else tick.bid
                tp_calc = local_original_entry + tp_distance if local_current_direction == mt5.ORDER_TYPE_BUY else local_original_entry - tp_distance
                
                # Margin tekshirish
                account_info = mt5.account_info()
                if account_info is None or account_info.leverage == 0:
                    logger.error("Failed to get account info or leverage is 0")
                    time.sleep(1)
                    continue
                approx_margin = (lot * symbol_info.contract_size * price) / account_info.leverage
                if approx_margin > account_info.margin_free:
                    logger.error("Not enough margin for additional position")
                    time.sleep(1)
                    continue

                # Order check
                request = {
                    "action": mt5.TRADE_ACTION_DEAL,
                    "symbol": symbol,
                    "volume": lot,
                    "type": local_current_direction,
                    "price": price,
                    "sl": local_current_sl,
                    "tp": tp_calc,
                    "deviation": deviation,
                    "type_time": mt5.ORDER_TIME_GTC,
                    "type_filling": fill_mode,
                }
                check = mt5.order_check(request)
                logger.info(f"Order check: retcode={check.retcode}, comment={getattr(check, 'comment', '')}")
                if check.retcode != mt5.TRADE_RETCODE_DONE:
                    logger.error(f"Order check failed: {check.retcode} - {check.comment}")
                    time.sleep(1)
                    continue
                
                # Order jo'natish
                result = mt5.order_send(request)
                logger.info(f"order_send result: retcode={result.retcode}, comment={getattr(result, 'comment', '')}, order={getattr(result, 'order', None)}, deal={getattr(result, 'deal', None)}")
                if result.retcode == mt5.TRADE_RETCODE_DONE:
                    logger.info(f"Added new position at {price}")
                else:
                    logger.error(f"Add position failed: {result.retcode} - {result.comment}")

            time.sleep(1)
        except Exception as e:
            logger.error(f"Monitor error: {str(e)}")
            time.sleep(5)

# Monitor thread ni ishga tushirish
monitor_thread = threading.Thread(target=monitor_trades, daemon=True)
monitor_thread.start()

# Telegram client ni ishga tushirish
try:
    with client:
        client.run_until_disconnected()
finally:
    mt5.shutdown()
    logger.info("MT5 shutdown completed")