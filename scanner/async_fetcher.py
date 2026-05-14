"""
Thin HTTP helper for Binance USD-M (USDT-margined) Futures public REST API.

BASE_URL points at the futures REST host (not spot). Endpoints used elsewhere include:
    GET /fapi/v1/ticker/24hr   — 24h stats per symbol (for sorting by volume).
    GET /fapi/v1/klines        — OHLCV arrays for building DataFrames.

The caller owns the aiohttp.ClientSession (connection pooling, shared timeout policy).

Example:
    async with aiohttp.ClientSession() as session:
        tickers = await fetch_json(session, "/fapi/v1/ticker/24hr")
        # tickers is a list of dicts; each dict has "symbol", "quoteVolume", etc.
"""
import aiohttp

BASE_URL = "https://fapi.binance.com"


async def fetch_json(session, endpoint, params=None):
    """
    Perform a GET request and parse JSON.

    Args:
        session:  aiohttp.ClientSession
        endpoint: Path beginning with "/", e.g. "/fapi/v1/klines"
        params:   Optional query dict, e.g. {"symbol": "BTCUSDT", "interval": "15m", "limit": 250}

    Returns:
        Parsed JSON (usually list or dict). No status-code check here — if Binance
        returns an error payload, it is returned as-is to the caller.

    Example:
        data = await fetch_json(
            session,
            "/fapi/v1/klines",
            {"symbol": "ETHUSDT", "interval": "1h", "limit": 10},
        )
        # data[0] might look like:
        # [1690000000000, "1800.0", "1810.0", "1795.0", "1805.0", "12345.67", ...]
    """
    url = f"{BASE_URL}{endpoint}"

    async with session.get(url, params=params, timeout=10) as response:
        return await response.json()
