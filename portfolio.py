"""
Portfolio tracker — load holdings from a JSON file and compute current values.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_portfolio(filepath: str) -> list[dict[str, Any]]:
    """Read portfolio holdings from *filepath*.

    Expected JSON structure::

        {
          "holdings": [
            {"coin": "BTCUSDT", "amount": 0.5, "buy_price": 45000},
            ...
          ]
        }
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"Portfolio file not found: {filepath}")

    with path.open(encoding="utf-8") as f:
        data = json.load(f)

    holdings = data.get("holdings", [])
    if not holdings:
        raise ValueError("Portfolio file has no 'holdings' entries.")
    return holdings


def calculate_portfolio(
    holdings: list[dict[str, Any]],
    tickers: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Merge holdings with live ticker data and compute P/L.

    *tickers* is a ``{symbol: {last_price, ...}}`` mapping from
    :func:`api.fetch_multiple_tickers`.

    Returns a list of enriched holding dicts.
    """
    rows: list[dict[str, Any]] = []
    for h in holdings:
        symbol = h["coin"].upper()
        amount = float(h["amount"])
        buy_price = float(h["buy_price"])
        ticker = tickers.get(symbol)
        if ticker is None:
            continue

        current_price = ticker["last_price"]
        cost = amount * buy_price
        value = amount * current_price
        pnl = value - cost
        pnl_pct = (pnl / cost * 100) if cost else 0.0

        rows.append(
            {
                "symbol": symbol,
                "amount": amount,
                "buy_price": buy_price,
                "current_price": current_price,
                "cost": cost,
                "value": value,
                "pnl": pnl,
                "pnl_pct": pnl_pct,
            }
        )
    return rows
