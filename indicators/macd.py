"""
MACD (Moving Average Convergence Divergence) with signal line and histogram.

Columns added:
    macd, signal, histogram — standard MACD line, 9-period signal of MACD, and their diff.
    macd_cross_up   — True on the bar where MACD crosses *above* the signal line.
    macd_cross_down — True on the bar where MACD crosses *below* the signal line.

Cross detection uses shift(1) vs current row, so only the exact crossover bar is True.

Example (simplified numbers):
    Prev bar: macd=0.5, signal=0.6  (macd below signal)
    This bar: macd=0.7, signal=0.65 (macd above signal)
    → macd_cross_up is True on this bar — interpreted as fresh bullish momentum in the
      strategy used by scanner.market_scanner.
"""
from ta.trend import MACD


def add_macd(df):
    """
    Compute MACD(12, 26, 9) and boolean crossover flags on df.

    Args:
        df: DataFrame with float column "close".

    Returns:
        df with columns macd, signal, histogram, macd_cross_up, macd_cross_down.
    """
    macd = MACD(
        close=df["close"],
        window_slow=26,
        window_fast=12,
        window_sign=9
    )

    df["macd"] = macd.macd()
    df["signal"] = macd.macd_signal()
    df["histogram"] = macd.macd_diff()

    df["macd_cross_up"] = (
        (df["macd"].shift(1) < df["signal"].shift(1)) &
        (df["macd"] > df["signal"])
    )

    df["macd_cross_down"] = (
        (df["macd"].shift(1) > df["signal"].shift(1)) &
        (df["macd"] < df["signal"])
    )

    return df
