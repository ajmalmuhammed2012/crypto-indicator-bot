"""
Market regime gate: only allow signals when volatility is not extremely dead.

Implementation detail:
    Uses ATR(14) at the latest bar divided by the latest close — a scale-free measure
    of typical range relative to price. If this ratio is above a fixed threshold (0.001
    = 0.1%), the function returns True and the scanner may emit a signal; otherwise the
    symbol is skipped entirely.

Numeric example:
    close = 50_000 USDT, atr = 75  →  atr/close = 0.0015  →  True  (passes, > 0.001)
    close = 50_000 USDT, atr = 40  →  atr/close = 0.0008 →  False (filtered out)

Note:
    config.settings.ATR_THRESHOLD exists but is not read here; the threshold is the
    literal 0.001 in this module. Changing the gate means editing this comparison.
"""


def is_trending_market(df):
    """
    Return True if the latest bar's ATR relative to price exceeds 0.1%.

    Args:
        df: pandas.DataFrame expected to contain columns "atr" and "close", typically
            produced by indicators.atr.add_atr followed by other indicators.

    Returns:
        bool — True to allow LONG/SHORT evaluation for this symbol on this run.
    """
    latest = df.iloc[-1]

    atr_ratio = latest["atr"] / latest["close"]

    return atr_ratio > 0.001
