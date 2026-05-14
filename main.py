"""
Entry point for the Crypto Indicator Bot.

What this project does (high level):
    1. Pulls the most liquid USDT perpetual futures pairs from Binance Futures.
    2. Downloads recent OHLCV candles per pair (see config.settings.INTERVAL).
    3. Computes trend/volatility indicators (EMA, MACD, ATR, Supertrend).
    4. Applies a simple "trending market" filter, then pattern rules for LONG vs SHORT.
    5. Sends the top few matching setups to Telegram as two messages (longs / shorts).

Example (how you run it):
    python main.py

    Under the hood this calls asyncio.run(run_scanner()), which performs one full scan
    and then exits. To run on a schedule (every 15 minutes, hourly, etc.), use cron,
    systemd timers, or a small wrapper loop — this file intentionally only runs once.
"""
import asyncio
from scanner.market_scanner import run_scanner

if __name__ == "__main__":
    asyncio.run(run_scanner())
