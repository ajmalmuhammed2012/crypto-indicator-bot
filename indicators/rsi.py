"""RSI (Relative Strength Index) for momentum filters, especially SHORT confirmation."""
from ta.momentum import RSIIndicator


def add_rsi(df, window=14):
    df["rsi"] = RSIIndicator(close=df["close"], window=window).rsi()
    return df
