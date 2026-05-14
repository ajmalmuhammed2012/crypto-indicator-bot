"""
Supertrend-style trailing stop indicator (ATR bands + direction state machine).

Given hl2 = (high + low) / 2 and a precomputed ATR column, builds:
    upperband = hl2 + multiplier * atr
    lowerband = hl2 - multiplier * atr

Default period is unused in the signature (ATR already fixed at 14 in add_atr); the
multiplier widens bands (e.g. 3 means bands are 3*ATR away from hl2).

Direction rules (simplified):
    - If close breaks above the *previous* upper band → direction becomes +1 (bullish).
    - If close breaks below the *previous* lower band → direction becomes -1 (bearish).
    - Otherwise direction stays; bands may "ratchet" (lower band steps up in uptrend,
      upper band steps down in downtrend) following classic Supertrend behavior.

Output columns:
    supertrend           — value of the active band line for each bar.
    supertrend_direction — +1 in bullish regime, -1 in bearish regime.

Example:
    After a sustained rally, direction is often +1 and supertrend tracks the lower band
    as a trailing support idea; the scanner requires supertrend_direction == 1 for LONG.
"""
import pandas as pd


def add_supertrend(df, period=10, multiplier=3):
    """
    Compute Supertrend line and direction. Mutates upperband/lowerband Series in-place
    during the loop (same algorithmic pattern as many reference implementations).

    Args:
        df: DataFrame with columns high, low, close, atr (call add_atr first).
        period: Reserved for API symmetry; ATR window is not controlled here.
        multiplier: Band width in ATR multiples (default 3).

    Returns:
        df with supertrend and supertrend_direction columns.

    Example:
        df = add_atr(df)
        df = add_supertrend(df, multiplier=3)
        bullish = df["supertrend_direction"].iloc[-1] == 1
    """
    hl2 = (df["high"] + df["low"]) / 2

    atr = df["atr"]

    upperband = hl2 + (multiplier * atr)
    lowerband = hl2 - (multiplier * atr)

    direction = [1]
    supertrend = [lowerband.iloc[0]]

    for i in range(1, len(df)):

        close = df["close"].iloc[i]

        prev_upper = upperband.iloc[i - 1]
        prev_lower = lowerband.iloc[i - 1]

        if close > prev_upper:
            direction.append(1)

        elif close < prev_lower:
            direction.append(-1)

        else:
            direction.append(direction[-1])

            if direction[-1] == 1:
                lowerband.iloc[i] = max(
                    lowerband.iloc[i],
                    prev_lower
                )
            else:
                upperband.iloc[i] = min(
                    upperband.iloc[i],
                    prev_upper
                )

        if direction[-1] == 1:
            supertrend.append(lowerband.iloc[i])
        else:
            supertrend.append(upperband.iloc[i])

    df["supertrend"] = pd.Series(supertrend)
    df["supertrend_direction"] = pd.Series(direction)

    return df
