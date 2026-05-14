"""
Exponential Moving Average (EMA) columns for trend context.

Adds:
    ema50  — medium-term trend (reacts faster than SMA of same length).
    ema200 — slow trend anchor; needs ~200 valid closes before values stabilize.

Typical usage in this project:
    The scanner checks whether price and the faster EMA sit on the same side of the
    slow EMA (e.g. LONG: close > ema200 and ema50 > ema200).

Example intuition (not real market data):
    If close=102, ema50=101, ema200=98  →  price and short EMA both above long EMA,
    often interpreted as bullish structure on that timeframe.
"""
from ta.trend import EMAIndicator


def add_ema(df):
    """
    Append ema50 and ema200 columns to df (mutates and returns the same DataFrame).

    Args:
        df: DataFrame with a float "close" column.

    Returns:
        The same df with new columns "ema50" and "ema200".

    Example:
        df = add_ema(df)
        # df["ema50"].iloc[-1] is the latest 50-period EMA of close
    """
    df["ema50"] = EMAIndicator(
        close=df["close"],
        window=50
    ).ema_indicator()

    df["ema200"] = EMAIndicator(
        close=df["close"],
        window=200
    ).ema_indicator()

    return df
