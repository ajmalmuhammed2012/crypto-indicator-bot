"""
Local visual dashboard for scanner signals.

Run:
    python -m dashboard.app

Then open:
    http://127.0.0.1:8080
"""
import asyncio
import math
import errno
from datetime import datetime, timezone
from pathlib import Path

import aiohttp
from aiohttp import web

from config.settings import CANDLE_LIMIT, INTERVAL, TOP_SIGNALS
from scanner.profiles import get_profile, serialize_profiles
from scanner.market_scanner import (
    add_strategy_indicators,
    build_signal,
    classify_signal,
    fetch_klines,
    get_top_pairs,
    select_top_signals,
)


PROJECTED_CANDLES = 24
STATIC_DIR = Path(__file__).parent / "static"
LAST_SCAN = {
    "profile": None,
    "longs": [],
    "shorts": [],
    "scanned_at": None,
}


def _clean_float(value):
    if value is None:
        return None
    try:
        if math.isnan(float(value)):
            return None
    except (TypeError, ValueError):
        return None
    return float(value)


def _iso_from_ms(value):
    return datetime.fromtimestamp(int(value) / 1000, tz=timezone.utc).isoformat()


def _interval_ms(interval=None):
    interval = interval or INTERVAL
    unit = interval[-1]
    amount = int(interval[:-1])
    factors = {
        "m": 60_000,
        "h": 3_600_000,
        "d": 86_400_000,
        "w": 604_800_000,
    }
    return amount * factors.get(unit, 60_000)


def _serialize_candles(df):
    rows = []
    for _, row in df.iterrows():
        rows.append({
            "time": _iso_from_ms(row["open_time"]),
            "closeTime": _iso_from_ms(row["close_time"]),
            "open": _clean_float(row["open"]),
            "high": _clean_float(row["high"]),
            "low": _clean_float(row["low"]),
            "close": _clean_float(row["close"]),
            "volume": _clean_float(row["volume"]),
            "ema50": _clean_float(row.get("ema50")),
            "ema200": _clean_float(row.get("ema200")),
            "supertrend": _clean_float(row.get("supertrend")),
            "supertrendDirection": int(row.get("supertrend_direction", 0)),
            "macd": _clean_float(row.get("macd")),
            "macdSignal": _clean_float(row.get("signal")),
            "histogram": _clean_float(row.get("histogram")),
            "rsi": _clean_float(row.get("rsi")),
        })
    return rows


def _project_candles(df, signal, profile, interval=None, count=PROJECTED_CANDLES):
    """
    Build a visual projection from the active setup.

    This is intentionally deterministic and uses the same indicator state as the signal:
    ATR for candle size, Supertrend/signal for direction, and MACD/recent drift for pace.
    """
    latest = df.iloc[-1]
    closes = df["close"].tail(24)
    recent_drift = float(closes.diff().dropna().mean() or 0)
    atr = max(float(latest["atr"]), float(latest["close"]) * 0.001, 1e-12)
    direction = 1 if signal == "LONG" else -1 if signal == "SHORT" else int(latest["supertrend_direction"])
    direction = direction or 1
    macd_pressure = float(latest["histogram"] or 0) / atr
    setup_step = direction * atr * profile.projection_step_multiplier
    blended_step = setup_step + (recent_drift * 0.35) + (macd_pressure * atr * 0.08)

    rows = []
    last_close = float(latest["close"])
    last_open_time = int(latest["open_time"])
    interval = _interval_ms(interval)

    for i in range(1, count + 1):
        damping = max(0.28, 1 - (i - 1) * profile.projection_damping)
        wave = math.sin(i * 0.85) * atr * 0.045
        open_price = last_close
        close_price = max(1e-12, open_price + (blended_step * damping) + wave)
        body_top = max(open_price, close_price)
        body_bottom = min(open_price, close_price)
        wick = atr * (0.34 + min(i, 8) * 0.012)
        rows.append({
            "time": datetime.fromtimestamp(
                (last_open_time + interval * i) / 1000,
                tz=timezone.utc,
            ).isoformat(),
            "closeTime": datetime.fromtimestamp(
                (last_open_time + interval * (i + 1)) / 1000,
                tz=timezone.utc,
            ).isoformat(),
            "open": open_price,
            "high": body_top + wick,
            "low": max(1e-12, body_bottom - wick),
            "close": close_price,
            "projected": True,
        })
        last_close = close_price

    return rows


async def _scan_selected(session, profile, interval=None):
    """
    Run one dashboard scan without sending Telegram messages.

    This mirrors scanner.run_scanner's selection flow: fetch top-volume pairs, analyze
    them concurrently, keep TOP_SIGNALS longs, and rank shorts by the same internal score.
    """
    pairs = await get_top_pairs(session)
    rows = []

    async def analyze(symbol):
        symbol, df = await fetch_klines(session, symbol, interval=interval)
        df = add_strategy_indicators(df)
        signal = classify_signal(df, profile)
        if not signal:
            return None
        return build_signal(symbol, signal, df.iloc[-1])

    results = await asyncio.gather(*(analyze(pair) for pair in pairs), return_exceptions=True)
    for result in results:
        if isinstance(result, dict):
            rows.append(result)

    return select_top_signals(rows)


async def index(_request):
    return web.FileResponse(STATIC_DIR / "index.html")


async def api_scan(request):
    """
    Manual scan endpoint used by the Run Scan button.

    The profile query/body value controls strictness. Results are stored in process memory
    so the Telegram button can send exactly what the operator reviewed on screen.
    """
    body = {}
    if request.can_read_body:
        try:
            body = await request.json()
        except Exception:
            body = {}
    profile = get_profile(body.get("profile") or request.query.get("profile"))
    interval = body.get("interval") or request.query.get("interval") or INTERVAL
    async with aiohttp.ClientSession() as session:
        longs, shorts = await _scan_selected(session, profile, interval=interval)

    LAST_SCAN.update({
        "profile": profile.key,
        "longs": longs,
        "shorts": shorts,
        "scanned_at": datetime.now(timezone.utc).isoformat(),
    })
    return web.json_response({
        "interval": interval,
        "candleLimit": CANDLE_LIMIT,
        "projectedCandles": PROJECTED_CANDLES,
        "profile": profile.key,
        "scannedAt": LAST_SCAN["scanned_at"],
        "longs": longs,
        "shorts": shorts,
    })


async def api_chart(request):
    symbol = request.match_info["symbol"].upper()
    profile = get_profile(request.query.get("profile") or LAST_SCAN["profile"])
    interval = request.query.get("interval") or INTERVAL
    async with aiohttp.ClientSession() as session:
        symbol, df = await fetch_klines(session, symbol, interval=interval)
    df = add_strategy_indicators(df)
    signal = classify_signal(df, profile) or request.query.get("signal", "").upper() or None
    latest = df.iloc[-1]
    payload = {
        "symbol": symbol,
        "signal": signal,
        "interval": interval,
        "candles": _serialize_candles(df),
        "projection": _project_candles(df, signal, profile, interval=interval),
        "latest": {
            "price": _clean_float(latest["close"]),
            "candleOpenTime": _iso_from_ms(latest["open_time"]),
            "validUntil": _iso_from_ms(latest["close_time"]),
            "ema50": _clean_float(latest["ema50"]),
            "ema200": _clean_float(latest["ema200"]),
            "atr": _clean_float(latest["atr"]),
            "rsi": _clean_float(latest["rsi"]),
            "macd": _clean_float(latest["macd"]),
            "macdSignal": _clean_float(latest["signal"]),
            "histogram": _clean_float(latest["histogram"]),
            "supertrendDirection": int(latest["supertrend_direction"]),
        },
    }
    return web.json_response(payload)


async def api_settings(_request):
    return web.json_response({
        "interval": INTERVAL,
        "intervalOptions": ["1m", "3m", "5m", "10m", "15m", "30m", "1h"],
        "candleLimit": CANDLE_LIMIT,
        "topSignals": TOP_SIGNALS,
        "projectionCandles": PROJECTED_CANDLES,
        "profiles": serialize_profiles(),
        "indicators": {
            "ema": [50, 200],
            "macd": {"fast": 12, "slow": 26, "signal": 9},
            "atr": 14,
            "supertrend": {"multiplier": 3},
            "rsi": 14,
        },
    })


async def api_send_alerts(_request):
    """
    Send the latest reviewed dashboard scan to Telegram.

    This intentionally does not rescan. The operator sees a result set first, then decides
    whether those exact LONG/SHORT rows should become Telegram notifications.
    """
    if not LAST_SCAN["profile"]:
        raise web.HTTPConflict(text="Run a scan before sending Telegram alerts.")
    if not LAST_SCAN["longs"] and not LAST_SCAN["shorts"]:
        raise web.HTTPConflict(text="The latest scan has no selected symbols to send.")

    from tg.telegram_sender import send_signal_messages

    await send_signal_messages(LAST_SCAN["longs"], LAST_SCAN["shorts"])
    return web.json_response({
        "sent": True,
        "profile": LAST_SCAN["profile"],
        "longCount": len(LAST_SCAN["longs"]),
        "shortCount": len(LAST_SCAN["shorts"]),
        "sentAt": datetime.now(timezone.utc).isoformat(),
    })


def create_app():
    app = web.Application()
    app.router.add_get("/", index)
    app.router.add_post("/api/scan", api_scan)
    app.router.add_get("/api/chart/{symbol}", api_chart)
    app.router.add_get("/api/settings", api_settings)
    app.router.add_post("/api/send-alerts", api_send_alerts)
    app.router.add_static("/static", STATIC_DIR)
    return app


if __name__ == "__main__":
    try:
        web.run_app(create_app(), host="127.0.0.1", port=8080)
    except OSError as exc:
        if exc.errno != errno.EADDRINUSE:
            raise
        print("Dashboard is already running at http://127.0.0.1:8080")
        print("Open that URL, or stop the other server and run this command again.")
