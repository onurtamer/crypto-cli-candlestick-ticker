"""
Binance Public API client and external data sources.

All endpoints used are **public** and require no API key.
"""

from __future__ import annotations

import json
import threading
from typing import Any, Callable

import requests

# ─── Endpoints ───────────────────────────────────────────────────────────────

BINANCE_KLINES = "https://api.binance.com/api/v3/klines"
BINANCE_TICKER_24H = "https://api.binance.com/api/v3/ticker/24hr"
BINANCE_WS_BASE = "wss://stream.binance.com:9443/ws"
FEAR_GREED_URL = "https://api.alternative.me/fng/"

# ─── REST helpers ────────────────────────────────────────────────────────────


def fetch_ohlcv(
    symbol: str,
    interval: str = "1d",
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Return *limit* OHLCV candles for *symbol* at *interval*."""
    params = {
        "symbol": symbol.upper(),
        "interval": interval,
        "limit": min(limit, 1000),
    }
    resp = requests.get(BINANCE_KLINES, params=params, timeout=10)
    resp.raise_for_status()
    return [
        {
            "open_time": int(k[0]),
            "open": float(k[1]),
            "high": float(k[2]),
            "low": float(k[3]),
            "close": float(k[4]),
            "volume": float(k[5]),
            "close_time": int(k[6]),
        }
        for k in resp.json()
    ]


def fetch_ticker_24h(symbol: str) -> dict[str, Any]:
    """24-hour rolling window ticker for a single *symbol*."""
    resp = requests.get(
        BINANCE_TICKER_24H, params={"symbol": symbol.upper()}, timeout=10
    )
    resp.raise_for_status()
    d = resp.json()
    return {
        "symbol": d["symbol"],
        "last_price": float(d["lastPrice"]),
        "price_change": float(d["priceChange"]),
        "price_change_pct": float(d["priceChangePercent"]),
        "high_24h": float(d["highPrice"]),
        "low_24h": float(d["lowPrice"]),
        "volume_24h": float(d["volume"]),
        "quote_volume_24h": float(d["quoteVolume"]),
    }


def fetch_all_tickers() -> list[dict[str, Any]]:
    """24-hour ticker for **every** trading pair (used for market overview)."""
    resp = requests.get(BINANCE_TICKER_24H, timeout=15)
    resp.raise_for_status()
    results = []
    for d in resp.json():
        try:
            results.append(
                {
                    "symbol": d["symbol"],
                    "last_price": float(d["lastPrice"]),
                    "price_change_pct": float(d["priceChangePercent"]),
                    "volume_24h": float(d["volume"]),
                    "quote_volume_24h": float(d["quoteVolume"]),
                }
            )
        except (KeyError, ValueError):
            continue
    return results


def fetch_multiple_tickers(
    symbols: list[str],
) -> dict[str, dict[str, Any]]:
    """Fetch 24h tickers for a specific set of symbols."""
    wanted = {s.upper() for s in symbols}
    all_t = fetch_all_tickers()
    return {t["symbol"]: t for t in all_t if t["symbol"] in wanted}


def fetch_fear_greed() -> dict[str, Any] | None:
    """Crypto Fear & Greed Index from alternative.me.  Returns *None* on failure."""
    try:
        resp = requests.get(FEAR_GREED_URL, params={"limit": 1}, timeout=5)
        resp.raise_for_status()
        entry = resp.json()["data"][0]
        return {
            "value": int(entry["value"]),
            "label": entry["value_classification"],
        }
    except Exception:
        return None


# ─── WebSocket (optional — requires ``websocket-client``) ────────────────────


class BinanceWebSocket:
    """Thin wrapper around the Binance kline WebSocket stream.

    Runs the socket in a daemon thread so callers are never blocked.
    """

    def __init__(
        self,
        symbol: str,
        interval: str = "1d",
        on_candle: Callable[[dict[str, Any]], None] | None = None,
        on_ticker: Callable[[float], None] | None = None,
    ) -> None:
        self.symbol = symbol.lower()
        self.interval = interval
        self._on_candle = on_candle
        self._on_ticker = on_ticker
        self._ws: Any = None
        self._thread: threading.Thread | None = None

    # -- public ---------------------------------------------------------------

    def start(self) -> None:
        try:
            import websocket  # type: ignore[import-untyped]
        except ImportError:
            raise RuntimeError(
                "websocket-client is required for --ws mode.\n"
                "Install it:  pip install websocket-client"
            )

        url = f"{BINANCE_WS_BASE}/{self.symbol}@kline_{self.interval}"
        self._ws = websocket.WebSocketApp(
            url,
            on_message=self._handle_msg,
            on_error=self._handle_err,
        )
        self._thread = threading.Thread(
            target=self._ws.run_forever, daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        if self._ws:
            self._ws.close()

    # -- private callbacks ----------------------------------------------------

    def _handle_msg(self, _ws: Any, raw: str) -> None:
        data = json.loads(raw)
        k = data.get("k", {})
        price = float(k.get("c", 0))
        if self._on_ticker and price:
            self._on_ticker(price)
        if k.get("x") and self._on_candle:
            self._on_candle(
                {
                    "open_time": int(k["t"]),
                    "open": float(k["o"]),
                    "high": float(k["h"]),
                    "low": float(k["l"]),
                    "close": float(k["c"]),
                    "volume": float(k["v"]),
                    "close_time": int(k["T"]),
                }
            )

    @staticmethod
    def _handle_err(_ws: Any, error: Any) -> None:  # noqa: ARG004
        pass  # Silently ignore — reconnection is caller's responsibility
