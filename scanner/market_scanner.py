"""
Async market scanner for Binance USDT-M perpetual futures.

Pipeline per scheduled run (see main.py):
    1. GET /fapi/v1/ticker/24hr → sort USDT symbols by 24h quote volume → top N pairs.
    2. For each pair in parallel: GET klines → build DataFrame → indicators → regime filter
       → LONG/SHORT rule check.
    3. Collect dicts like {"pair": "BTCUSDT", "signal": "LONG", "price": 67000.12}.
    4. Split into longs/shorts, cap each list at TOP_SIGNALS, send two Telegram messages.

LONG rule (all must hold on the *latest* closed candle row):
    - close > ema200 and ema50 > ema200  (price and medium EMA above slow EMA)
    - macd_cross_up                       (fresh bullish MACD crossover)
    - supertrend_direction == 1           (Supertrend bullish state)

SHORT rule: mirrored with below / cross_down / direction == -1.

Symbols that fail API calls, lack data, or do not match print to stdout and return None.
"""
import asyncio
import aiohttp
import pandas as pd
from scanner.async_fetcher import fetch_json
from indicators.ema import add_ema
from indicators.macd import add_macd
from indicators.atr import add_atr
from indicators.supertrend import add_supertrend
from filters.market_regime import is_trending_market
from tg.telegram_sender import send_signal_messages
from config.settings import INTERVAL, CANDLE_LIMIT, TOP_PAIRS, TOP_SIGNALS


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


async def fetch_klines(session, symbol):
    """
    Download recent OHLCV for one symbol and return a typed DataFrame.

    Binance kline rows are string arrays; numeric columns are cast to float here.

    Args:
        session: aiohttp session.
        symbol:  e.g. "BNBUSDT"

    Returns:
        Tuple (symbol, df) where df has at least open, high, low, close, volume floats.

    Example:
        symbol, df = await fetch_klines(session, "BTCUSDT")
        # df["close"].iloc[-1] is the latest close in the requested interval
    """
    data = await fetch_json(
        session,
        "/fapi/v1/klines",
        {
            "symbol": symbol,
            "interval": INTERVAL,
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

    None means: exception, insufficient/invalid data path, failed regime filter, or
    no LONG/SHORT pattern on the latest bar.

    Example successful return value:
        {"pair": "SOLUSDT", "signal": "LONG", "price": 145.23}

    Args:
        session: shared aiohttp session.
        symbol:  Binance futures symbol string.

    Returns:
        Optional dict with keys pair, signal ("LONG"|"SHORT"), price (4dp rounded close).
    """
    try:
        symbol, df = await fetch_klines(session, symbol)

        df = add_ema(df)
        df = add_macd(df)
        df = add_atr(df)
        df = add_supertrend(df)

        latest = df.iloc[-1]

        if not is_trending_market(df):
            return None

        signal = None

        if (
            latest["close"] > latest["ema200"]
            and latest["ema50"] > latest["ema200"]
            and latest["macd_cross_up"]
            and latest["supertrend_direction"] == 1
        ):
            signal = "LONG"

        elif (
            latest["close"] < latest["ema200"]
            and latest["ema50"] < latest["ema200"]
            and latest["macd_cross_down"]
            and latest["supertrend_direction"] == -1
        ):
            signal = "SHORT"

        if signal:
            return {
                "pair": symbol,
                "signal": signal,
                "price": round(latest["close"], 4)
            }

    except Exception as e:
        print(f"{symbol}: {e}")

    return None


async def run_scanner():
    """
    Orchestrate one complete scan: top pairs → parallel analysis → Telegram.

    asyncio.gather runs all analyze_symbol tasks concurrently (I/O bound to Binance).
    Results are filtered to truthy dicts; order of longs/shorts follows gather completion
    order among matches, then [:TOP_SIGNALS] slices take the first up to N of each side.

    Example:
        If 10 symbols match LONG, only the first TOP_SIGNALS in the gathered list appear
        in the Telegram long message; there is no secondary sort by strength here.
    """
    async with aiohttp.ClientSession() as session:

        pairs = await get_top_pairs(session)

        tasks = [
            analyze_symbol(session, pair)
            for pair in pairs
        ]

        results = await asyncio.gather(*tasks)

        signals = [x for x in results if x]

        longs = [x for x in signals if x["signal"] == "LONG"][:TOP_SIGNALS]
        shorts = [x for x in signals if x["signal"] == "SHORT"][:TOP_SIGNALS]

        await send_signal_messages(longs, shorts)

        print("Scan complete.")
