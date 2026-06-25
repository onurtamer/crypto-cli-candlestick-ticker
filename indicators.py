"""
Technical analysis indicators for crypto price data.

All functions are pure — they take a list of prices (floats) and return
a list of the same length where early values that cannot be computed
yet are set to ``None``.
"""

from __future__ import annotations

import statistics
from typing import Any


# ─── Moving Averages ─────────────────────────────────────────────────────────


def sma(prices: list[float], period: int = 20) -> list[float | None]:
    """Simple Moving Average."""
    result: list[float | None] = []
    for i in range(len(prices)):
        if i < period - 1:
            result.append(None)
        else:
            window = prices[i - period + 1 : i + 1]
            result.append(sum(window) / period)
    return result


def ema(prices: list[float], period: int = 20) -> list[float | None]:
    """Exponential Moving Average."""
    result: list[float | None] = []
    k = 2.0 / (period + 1)
    for i in range(len(prices)):
        if i < period - 1:
            result.append(None)
        elif i == period - 1:
            # Seed with SMA
            result.append(sum(prices[:period]) / period)
        else:
            prev = result[-1]
            assert prev is not None
            result.append(prices[i] * k + prev * (1 - k))
    return result


# ─── Oscillators ─────────────────────────────────────────────────────────────


def rsi(prices: list[float], period: int = 14) -> list[float | None]:
    """Relative Strength Index (Wilder's smoothing)."""
    if len(prices) < period + 1:
        return [None] * len(prices)

    result: list[float | None] = [None] * period
    deltas = [prices[i] - prices[i - 1] for i in range(1, len(prices))]

    gains = [max(d, 0) for d in deltas[:period]]
    losses = [-min(d, 0) for d in deltas[:period]]

    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period

    if avg_loss == 0:
        result.append(100.0)
    else:
        rs = avg_gain / avg_loss
        result.append(100.0 - 100.0 / (1.0 + rs))

    for i in range(period, len(deltas)):
        gain = max(deltas[i], 0)
        loss = -min(deltas[i], 0)
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period
        if avg_loss == 0:
            result.append(100.0)
        else:
            rs = avg_gain / avg_loss
            result.append(100.0 - 100.0 / (1.0 + rs))
    return result


# ─── Volatility ──────────────────────────────────────────────────────────────


def bollinger_bands(
    prices: list[float],
    period: int = 20,
    num_std: float = 2.0,
) -> tuple[list[float | None], list[float | None], list[float | None]]:
    """Bollinger Bands: returns ``(upper, middle, lower)``."""
    middle = sma(prices, period)
    upper: list[float | None] = []
    lower: list[float | None] = []
    for i in range(len(prices)):
        if middle[i] is None:
            upper.append(None)
            lower.append(None)
        else:
            window = prices[i - period + 1 : i + 1]
            std = statistics.pstdev(window)
            upper.append(middle[i] + num_std * std)
            lower.append(middle[i] - num_std * std)
    return upper, middle, lower


# ─── Candle Transformations ──────────────────────────────────────────────────


def to_heikin_ashi(candles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert standard OHLCV candles to Heikin-Ashi candles."""
    ha: list[dict[str, Any]] = []
    for i, c in enumerate(candles):
        ha_close = (c["open"] + c["high"] + c["low"] + c["close"]) / 4.0
        if i == 0:
            ha_open = (c["open"] + c["close"]) / 2.0
        else:
            ha_open = (ha[i - 1]["open"] + ha[i - 1]["close"]) / 2.0
        ha_high = max(c["high"], ha_open, ha_close)
        ha_low = min(c["low"], ha_open, ha_close)
        ha.append(
            {
                "open_time": c["open_time"],
                "open": ha_open,
                "high": ha_high,
                "low": ha_low,
                "close": ha_close,
                "volume": c["volume"],
                "close_time": c["close_time"],
            }
        )
    return ha
