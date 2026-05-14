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

Volatility / risk:
    ATR_RATIO_LONG / ATR_RATIO_SHORT — Used by filters.market_regime.is_trending_market
        (SHORT uses a higher floor so shorts fire less often in dead chop).
    SHORT_RSI_MIN / SHORT_RSI_MAX — RSI band for SHORT-only confirmation.
    SHORT_REQUIRE_BEARISH_CANDLE — If True, last candle must be red (close < open).
    ATR_THRESHOLD, RISK_REWARD — Reserved / Telegram display reference.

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

# Regime: ATR(14)/close — LONG uses looser floor; SHORT needs more range (fewer chop fades).
ATR_RATIO_LONG = 0.001
ATR_RATIO_SHORT = 0.00125

# SHORT-only: RSI band avoids extreme oversold (violent bounces) and late overbought shorts.
SHORT_RSI_MIN = 22.0
SHORT_RSI_MAX = 46.0

# If True, last candle must be bearish (close < open) for a SHORT signal.
SHORT_REQUIRE_BEARISH_CANDLE = True
