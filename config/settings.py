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
    TOP_SIGNALS   — Max LONG rows and max SHORT rows shown in the dashboard/Telegram.

Strategy defaults:
    ATR_RATIO_LONG / ATR_RATIO_SHORT — Used by filters.market_regime.is_trending_market
        and as the Medium profile baseline.
    LONG_RSI_MIN / SHORT_RSI_MIN / SHORT_RSI_MAX — Momentum gates used by profiles.
    *_REQUIRE_*_CANDLE — Candle body confirmation used by Medium/High profiles.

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

# Regime: ATR(14)/close — minimum ratio for trending market (same for LONG and SHORT).
ATR_RATIO_LONG = 0.00125
ATR_RATIO_SHORT = 0.00125

# SHORT-only: RSI band avoids extreme oversold (violent bounces) and late overbought shorts.
SHORT_RSI_MIN = 22.0
SHORT_RSI_MAX = 46.0

# LONG-only: RSI above minimum to avoid weak longs in oversold bounces.
LONG_RSI_MIN = 54.0

# If True, last candle must be bearish (close < open) for a SHORT signal.
SHORT_REQUIRE_BEARISH_CANDLE = True

# If True, last candle must be bullish (close > open) for a LONG signal.
LONG_REQUIRE_BULLISH_CANDLE = True
