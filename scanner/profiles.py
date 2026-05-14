"""
Scan profiles used by the visual dashboard.

The command-line Telegram scanner keeps using the project defaults. The dashboard can
request one of these profiles before a scan to tune how selective the stock/coin picking
should be without changing config/settings.py.
"""
from dataclasses import dataclass

from config.settings import (
    ATR_RATIO_LONG,
    ATR_RATIO_SHORT,
    LONG_REQUIRE_BULLISH_CANDLE,
    LONG_RSI_MIN,
    SHORT_REQUIRE_BEARISH_CANDLE,
    SHORT_RSI_MAX,
    SHORT_RSI_MIN,
)


@dataclass(frozen=True)
class ScanProfile:
    """A compact set of strategy knobs for LONG/SHORT filtering and projection shape."""

    key: str
    label: str
    description: str
    atr_ratio_long: float
    atr_ratio_short: float
    long_rsi_min: float
    short_rsi_min: float
    short_rsi_max: float
    long_require_bullish_candle: bool
    short_require_bearish_candle: bool
    min_ema_atr_distance: float
    require_short_cross_down: bool
    projection_step_multiplier: float
    projection_damping: float


PROFILES = {
    "low": ScanProfile(
        key="low",
        label="Low",
        description="More exploratory. Looser filters allow earlier and weaker setups.",
        atr_ratio_long=ATR_RATIO_LONG * 0.8,
        atr_ratio_short=ATR_RATIO_SHORT * 0.8,
        long_rsi_min=max(45.0, LONG_RSI_MIN - 4.0),
        short_rsi_min=max(10.0, SHORT_RSI_MIN - 4.0),
        short_rsi_max=min(55.0, SHORT_RSI_MAX + 4.0),
        long_require_bullish_candle=False,
        short_require_bearish_candle=False,
        min_ema_atr_distance=0.0,
        require_short_cross_down=False,
        projection_step_multiplier=0.12,
        projection_damping=0.030,
    ),
    "medium": ScanProfile(
        key="medium",
        label="Medium",
        description="Balanced. Matches the current notification rules and indicator setup.",
        atr_ratio_long=ATR_RATIO_LONG,
        atr_ratio_short=ATR_RATIO_SHORT,
        long_rsi_min=LONG_RSI_MIN,
        short_rsi_min=SHORT_RSI_MIN,
        short_rsi_max=SHORT_RSI_MAX,
        long_require_bullish_candle=LONG_REQUIRE_BULLISH_CANDLE,
        short_require_bearish_candle=SHORT_REQUIRE_BEARISH_CANDLE,
        min_ema_atr_distance=0.0,
        require_short_cross_down=False,
        projection_step_multiplier=0.16,
        projection_damping=0.035,
    ),
    "high": ScanProfile(
        key="high",
        label="High",
        description="Strict. Fewer, cleaner trades with stronger volatility and trend separation.",
        atr_ratio_long=ATR_RATIO_LONG * 1.35,
        atr_ratio_short=ATR_RATIO_SHORT * 1.35,
        long_rsi_min=LONG_RSI_MIN + 4.0,
        short_rsi_min=SHORT_RSI_MIN + 4.0,
        short_rsi_max=SHORT_RSI_MAX - 4.0,
        long_require_bullish_candle=True,
        short_require_bearish_candle=True,
        min_ema_atr_distance=0.8,
        require_short_cross_down=True,
        projection_step_multiplier=0.20,
        projection_damping=0.045,
    ),
}


def get_profile(key):
    """Return a profile by key, falling back to medium for unknown or missing values."""
    return PROFILES.get((key or "medium").lower(), PROFILES["medium"])


def serialize_profiles():
    """Return profile metadata for UI controls without exposing implementation objects."""
    return [
        {
            "key": profile.key,
            "label": profile.label,
            "description": profile.description,
            "rules": {
                "atrRatioLong": profile.atr_ratio_long,
                "atrRatioShort": profile.atr_ratio_short,
                "longRsiMin": profile.long_rsi_min,
                "shortRsiMin": profile.short_rsi_min,
                "shortRsiMax": profile.short_rsi_max,
                "longRequireBullishCandle": profile.long_require_bullish_candle,
                "shortRequireBearishCandle": profile.short_require_bearish_candle,
                "minEmaAtrDistance": profile.min_ema_atr_distance,
                "requireShortCrossDown": profile.require_short_cross_down,
                "projectionStepMultiplier": profile.projection_step_multiplier,
                "projectionDamping": profile.projection_damping,
            },
        }
        for profile in PROFILES.values()
    ]
