"""
Average True Range (ATR) — measures typical candle range including gaps via true range.

Window 14 is a common default. ATR is in *price units* (same as the quote), not percent.

Used here for:
    1. filters.market_regime — atr/close as a volatility ratio.
    2. indicators.supertrend — widens/narrows bands around median price.

Example:
    If BTC swings ~500 USDT per bar on average, atr might be ~500. For a 50k close,
    atr/close ≈ 0.01 (1%), well above the 0.001 regime threshold used in this project.
"""
from ta.volatility import AverageTrueRange


def add_atr(df):
    """
    Append a 14-period ATR column named "atr".

    Args:
        df: DataFrame with float columns "high", "low", "close".

    Returns:
        Same df with "atr" column.

    Example:
        df = add_atr(df)
        latest_atr = df["atr"].iloc[-1]
    """
    atr = AverageTrueRange(
        high=df["high"],
        low=df["low"],
        close=df["close"],
        window=14
    )

    df["atr"] = atr.average_true_range()

    return df
