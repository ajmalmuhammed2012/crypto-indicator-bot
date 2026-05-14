"""
Async market scanner for Binance USDT-M perpetual futures.

Pipeline per scheduled run (see main.py):
    1. GET /fapi/v1/ticker/24hr → sort USDT symbols by 24h quote volume → top N pairs.
    2. For each pair in parallel: GET klines → build DataFrame → indicators → rules.
    3. Collect dicts like {"pair": "BTCUSDT", "signal": "LONG", "price": 67000.12}.
    4. Split into longs/shorts, cap each list at TOP_SIGNALS, send two Telegram messages.

LONG (latest bar):
    - ATR/close > profile ATR floor
    - close > ema200, ema50 > ema200, macd_cross_up, supertrend_direction == 1
    - RSI > profile LONG floor
    - Optional bullish candle and EMA/ATR distance checks by profile

SHORT (latest bar):
    - ATR/close > profile ATR floor
    - close < ema50 and ema50 < ema200 (price below both averages)
    - supertrend_direction == -1
    - RSI inside the profile SHORT band — avoids extreme oversold bounces
    - Optional bearish candle and EMA/ATR distance checks by profile
    - MACD bearish: line under signal, negative histogram, and either a fresh cross down
      or histogram still falling vs previous bar (momentum, not a one-off glitch)

SHORT candidates are ranked by (ema200 - close) / ATR (distance under trend vs volatility)
before taking the top TOP_SIGNALS.
"""
import asyncio
import aiohttp
import pandas as pd
from scanner.async_fetcher import fetch_json
from indicators.ema import add_ema
from indicators.macd import add_macd
from indicators.atr import add_atr
from indicators.supertrend import add_supertrend
from indicators.rsi import add_rsi
from filters.market_regime import is_trending_market
from scanner.profiles import get_profile
from config.settings import (
    INTERVAL,
    CANDLE_LIMIT,
    TOP_PAIRS,
    TOP_SIGNALS,
)


def _short_macd_confirmed(latest, prev):
    """Bearish MACD with momentum: not only a shallow one-bar flicker."""
    if latest["macd"] >= latest["signal"]:
        return False
    if latest["histogram"] >= 0:
        return False
    return bool(
        latest["macd_cross_down"]
        or latest["histogram"] < prev["histogram"]
    )


def add_strategy_indicators(df):
    """
    Apply the exact indicator stack used by both Telegram scans and the dashboard.

    Indicator values:
        EMA 50/200, MACD 12/26/9, ATR 14, Supertrend multiplier 3, RSI 14.
    """
    df = add_ema(df)
    df = add_macd(df)
    df = add_atr(df)
    df = add_supertrend(df)
    df = add_rsi(df)
    return df


def classify_signal(df, profile=None):
    """
    Return LONG/SHORT/None for the latest candle using the scanner's real rules.

    The dashboard can pass a scan profile to tighten or loosen stock/coin selection.
    When no profile is supplied, this uses the medium profile, which mirrors the
    notification rules configured in config/settings.py.
    """
    profile = profile or get_profile("medium")
    latest = df.iloc[-1]
    prev = df.iloc[-2]

    if pd.isna(latest["rsi"]):
        return None

    if (
        is_trending_market(df, profile.atr_ratio_long)
        and latest["close"] > latest["ema200"]
        and latest["ema50"] > latest["ema200"]
        and latest["macd_cross_up"]
        and latest["supertrend_direction"] == 1
        and latest["rsi"] > profile.long_rsi_min
        and (not profile.long_require_bullish_candle or latest["close"] > latest["open"])
        and ((latest["close"] - latest["ema200"]) / max(latest["atr"], 1e-12) >= profile.min_ema_atr_distance)
    ):
        return "LONG"

    if (
        is_trending_market(df, profile.atr_ratio_short)
        and latest["close"] < latest["ema50"]
        and latest["ema50"] < latest["ema200"]
        and latest["supertrend_direction"] == -1
        and profile.short_rsi_min < latest["rsi"] < profile.short_rsi_max
        and (not profile.short_require_bearish_candle or latest["close"] < latest["open"])
        and ((latest["ema200"] - latest["close"]) / max(latest["atr"], 1e-12) >= profile.min_ema_atr_distance)
        and (not profile.require_short_cross_down or latest["macd_cross_down"])
        and _short_macd_confirmed(latest, prev)
    ):
        return "SHORT"

    return None


def build_signal(symbol, signal, latest):
    """
    Create the same signal dict shape sent to Telegram.

    SHORT rows keep _score for ranking until the final Telegram/dashboard selection.
    """
    out = {
        "pair": symbol,
        "signal": signal,
        "price": round(latest["close"], 4),
    }
    if signal == "SHORT":
        atr = max(float(latest["atr"]), 1e-12)
        out["_score"] = float((latest["ema200"] - latest["close"]) / atr)
    return out


def select_top_signals(signals):
    """
    Split analyzed rows into final LONG/SHORT lists for dashboard and Telegram.

    LONG rows keep exchange-volume order from the scan. SHORT rows are ranked by their
    distance below EMA200 in ATR units, which favors cleaner downside trend separation.
    """
    longs = [row for row in signals if row["signal"] == "LONG"][:TOP_SIGNALS]

    shorts_raw = [row for row in signals if row["signal"] == "SHORT"]
    shorts_raw.sort(key=lambda row: row.get("_score", 0.0), reverse=True)
    shorts = []
    for row in shorts_raw[:TOP_SIGNALS]:
        row = dict(row)
        row.pop("_score", None)
        shorts.append(row)

    return longs, shorts


async def get_top_pairs(session):
    """
    Return futures USDT symbols with highest 24h quote volume.

    Filters to symbols ending in "USDT" (e.g. BTCUSDT, ETHUSDT). Stablecoin-quoted
    pairs that still end in USDT are included — the filter is suffix-based only.

    Example:
        If TOP_PAIRS is 5, you might get ["BTCUSDT","ETHUSDT","SOLUSDT",...] for that run.

    Args:
        session: aiohttp client bound to Binance futures REST.

    Returns:
        List[str] of length min(TOP_PAIRS, available matches).
    """
    data = await fetch_json(session, "/fapi/v1/ticker/24hr")

    pairs = sorted(
        [x for x in data if x["symbol"].endswith("USDT")],
        key=lambda x: float(x["quoteVolume"]),
        reverse=True
    )

    return [x["symbol"] for x in pairs[:TOP_PAIRS]]


async def fetch_klines(session, symbol, interval=None):
    """
    Download recent OHLCV for one symbol and return a typed DataFrame.

    Binance kline rows are string arrays; numeric columns are cast to float here.

    Args:
        session: aiohttp session.
        symbol:  e.g. "BNBUSDT"
        interval: Binance kline interval string, e.g. "15m".

    Returns:
        Tuple (symbol, df) where df has at least open, high, low, close, volume floats.

    Example:
        symbol, df = await fetch_klines(session, "BTCUSDT", interval="5m")
        # df["close"].iloc[-1] is the latest close in the requested interval
    """
    data = await fetch_json(
        session,
        "/fapi/v1/klines",
        {
            "symbol": symbol,
            "interval": interval or INTERVAL,
            "limit": CANDLE_LIMIT
        }
    )

    df = pd.DataFrame(data, columns=[
        "open_time","open","high","low","close","volume",
        "close_time","qav","trades","tbav","tqav","ignore"
    ])

    for col in ["open","high","low","close","volume"]:
        df[col] = df[col].astype(float)

    return symbol, df


async def analyze_symbol(session, symbol):
    """
    Run the full indicator stack and return a signal dict or None.

    None means: exception, insufficient/invalid data path, or no LONG/SHORT pattern.

    Example successful return value:
        {"pair": "SOLUSDT", "signal": "LONG", "price": 145.23}

    Args:
        session: shared aiohttp session.
        symbol:  Binance futures symbol string.

    Returns:
        Optional dict with keys pair, signal ("LONG"|"SHORT"), price (4dp rounded close).
        SHORT rows may include internal _score for ranking (stripped before Telegram).
    """
    try:
        symbol, df = await fetch_klines(session, symbol)

        df = add_strategy_indicators(df)
        latest = df.iloc[-1]
        signal = classify_signal(df)

        if signal:
            return build_signal(symbol, signal, latest)

    except Exception as e:
        print(f"{symbol}: {e}")

    return None


async def run_scanner():
    """
    Orchestrate one complete scan: top pairs → parallel analysis → Telegram.

    asyncio.gather runs all analyze_symbol tasks concurrently (I/O bound to Binance).
    SHORT list is sorted by internal _score (desc) before applying TOP_SIGNALS.
    """
    async with aiohttp.ClientSession() as session:

        pairs = await get_top_pairs(session)

        tasks = [
            analyze_symbol(session, pair)
            for pair in pairs
        ]

        results = await asyncio.gather(*tasks)

        signals = [x for x in results if x]

        longs, shorts = select_top_signals(signals)

        # Telegram stays as the delivery layer for the CLI scanner. Importing it here
        # keeps dashboard-only usage from needing Telegram credentials until alerts send.
        from tg.telegram_sender import send_signal_messages

        await send_signal_messages(longs, shorts)

        print("Scan complete.")
