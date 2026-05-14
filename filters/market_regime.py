"""
Market regime gate: only allow signals when volatility is not extremely dead.

Implementation detail:
    Uses ATR(14) at the latest bar divided by the latest close. LONG and SHORT can use
    different minimum ratios via is_trending_market(df, min_ratio=...).

Numeric example:
    close = 50_000 USDT, atr = 75  →  atr/close = 0.0015  →  passes for default LONG ratio 0.001
    close = 50_000 USDT, atr = 40  →  atr/close = 0.0008 →  fails default LONG gate

Thresholds default from config.settings (ATR_RATIO_LONG / ATR_RATIO_SHORT).
"""
from config.settings import ATR_RATIO_LONG


def is_trending_market(df, min_ratio=None):
    """
    Return True if the latest bar's ATR/close exceeds min_ratio.

    Args:
        df: DataFrame with "atr" and "close".
        min_ratio: Minimum ATR/close. If None, uses ATR_RATIO_LONG from config.settings.

    Returns:
        bool
    """
    if min_ratio is None:
        min_ratio = ATR_RATIO_LONG

    latest = df.iloc[-1]
    atr_ratio = latest["atr"] / latest["close"]
    return atr_ratio > min_ratio
