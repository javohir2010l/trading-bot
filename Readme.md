XAUUSD Trading Bot
This is an automated trading bot that processes trading signals for XAUUSD (Gold) from a specified Telegram channel and executes trades on the MetaTrader 5 (MT5) platform. The bot supports opening buy/sell positions, updating stop-loss (SL) levels, and adding grid-based positions based on drawdown.
Features

Telegram Signal Parsing: Detects buy/sell signals and SL/TP updates from a Telegram channel.
MT5 Integration: Executes trades on MetaTrader 5 using the MetaTrader5 Python library.
Grid Trading: Opens additional positions when drawdown exceeds a threshold (default: 10 pips).
Logging: Logs all actions, errors, and trade results to trading_bot.log and the console.
Safe Shutdown: Handles graceful termination with MT5 cleanup.

Requirements

Operating System: Windows 10 or 11 (64-bit).
Python: Version 3.10 (recommended, as MetaTrader5 may not support Python 3.13).
MetaTrader 5 Terminal: Installed and running.
Telegram API Credentials: api_id and api_hash from https://my.telegram.org.
MT5 Account: Valid MT5 account credentials (login, password, server).

Python Dependencies
Install the required packages using requirements.txt:
telethon==1.36.0
MetaTrader5==5.0.45

Installation
1. Install Python 3.10

Download Python 3.10 from the official website: https://www.python.org/downloads/release/python-31014/
Choose the Windows Installer (64-bit).


Run the installer:
Check Add Python 3.10 to PATH.
Select Install Now.


Verify installation:python --version

Output should be Python 3.10.x.

2. Set Up Virtual Environment

Open Command Prompt (cmd) or PowerShell.
Create a virtual environment:python -m venv venv


Activate the virtual environment:venv\Scripts\activate

You’ll see (venv) in the prompt.

3. Install Dependencies

Upgrade pip:pip install --upgrade pip


Install dependencies:pip install -r requirements.txt

If MetaTrader5 installation fails:
Download the wheel file from https://pypi.org/project/MetaTrader5/5.0.45/#files (MetaTrader5-5.0.45-py3-none-any.whl).
Install it:pip install path\to\MetaTrader5-5.0.45-py3-none-any.whl


Alternatively, install from source:git clone https://github.com/MetaQuotes/MetaTrader5.git
cd MetaTrader5
python setup.py install

Ensure Git is installed: https://git-scm.com/download/win



4. Install MetaTrader 5

Download MetaTrader 5 from your broker’s website or https://www.metatrader5.com.
Install and log in with your MT5 account (demo or real).
Ensure the MT5 terminal is running and connected to your broker’s server.

5. Configure Telegram API

Go to https://my.telegram.org and log in with your Telegram account.
Create an app to get api_id and api_hash.
Note your Telegram channel name or ID (e.g., @YourSignalChannel).

6. Configure the Bot
Edit main.py to add your credentials:
api_id = 'YOUR_API_ID'  # From https://my.telegram.org
api_hash = 'YOUR_API_HASH'
channel = '@YourSignalChannel'  # Telegram channel name or ID
account = 12345678  # MT5 account login
password = 'your_password'  # MT5 account password
server = 'your_server'  # MT5 server (e.g., ICMarkets-Live10)

Usage

Open Command Prompt or PowerShell and navigate to the bot’s directory:cd path\to\bot\directory


Activate the virtual environment:venv\Scripts\activate


Run the bot:python main.py


On first run, authenticate with Telegram using your phone number and the SMS code.
The bot will monitor the Telegram channel for signals (e.g., “XAUUSD BUY 2500.00 SL 2480.00 TP 2550.00” or “Move SL to 2490”) and execute trades on MT5.

Signal Format
The bot expects signals in formats like:

XAUUSD BUY SL 2480.00 TP 2550.00
XAUUSD SELL 2500.00 SL 2520.00
Update SL to 2490
Move SL 2490To customize parsing, provide sample signal messages to adjust regex patterns.

Logs

Logs are saved to trading_bot.log and printed to the console.
Check logs for trade actions, errors, or connection issues.

Testing

Always test in a demo MT5 account first to avoid financial risks.
Verify signal parsing, trade execution, and SL updates.
Monitor trading_bot.log for detailed output.

Troubleshooting

MetaTrader5 Installation Fails:
Run pip install MetaTrader5==5.0.45 --verbose and check the output.
Ensure MT5 terminal is running.


Connection Issues:
Verify MT5 credentials and server connection in main.py.
Ensure MT5 terminal is open.


Signal Parsing Issues:
Share sample signal messages to refine regex patterns.



Notes

The bot uses a grid strategy, opening additional positions every 10 pips of drawdown. Adjust drawdown_pips in main.py if needed.
Maximum position limits or auto-close logic can be added upon request.
For real accounts, ensure sufficient margin and test thoroughly.

Contributing
Submit issues or pull requests for improvements. For custom signal formats or additional features (e.g., email alerts, retry logic), contact the developer.