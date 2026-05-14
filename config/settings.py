"""
Central configuration for the scanner and notifier.

Secrets (loaded from .env via python-dotenv):
    TELEGRAM_TOKEN   — Bot token from @BotFather.
    TELEGRAM_CHAT_ID — Destination chat/channel numeric ID.

Scanner tuning (non-secret):
    INTERVAL      — Binance kline interval string, e.g. "15m" = one candle per 15 minutes.
    CANDLE_LIMIT  — How many recent candles to request per symbol (must be enough for
                    slow indicators; EMA 200 needs at least ~200 rows of valid data).
    TOP_PAIRS     — After sorting futures USDT pairs by 24h quote volume, take this many.
    TOP_SIGNALS   — Max LONG rows and max SHORT rows included in each Telegram message.

Volatility / risk constants (available for future use or other modules):
    ATR_THRESHOLD — Defined here for reference; the live regime filter in
                    filters.market_regime currently compares atr/close to 0.001 inline.
    RISK_REWARD   — Documented target ratio; Telegram copy in tg/telegram_sender uses
                    fixed -1%/+2% style levels for display, not this constant directly.

Example .env keys (values are fake):
    TELEGRAM_TOKEN=123456:ABC-DEF...
    TELEGRAM_CHAT_ID=-1001234567890
"""
import os
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

INTERVAL = "15m"
CANDLE_LIMIT = 250
TOP_PAIRS = 75
TOP_SIGNALS = 5

ATR_THRESHOLD = 0.0015
RISK_REWARD = 2
