#!/usr/bin/env python3
"""
Crypto-CLI Candlestick Ticker
==============================
Terminal-based cryptocurrency dashboard powered by Binance Public API.

Modes:
    python main.py                              # Default chart
    python main.py --coin ETHUSDT --days 50     # Custom chart
    python main.py --live                       # Auto-refresh dashboard
    python main.py --ws                         # WebSocket real-time
    python main.py --watchlist BTC,ETH,SOL      # Multi-coin watchlist
    python main.py --market                     # Top gainers / losers
    python main.py --portfolio portfolio.json   # Portfolio tracker
    python main.py --compare BTCUSDT ETHUSDT    # Normalized comparison
    python main.py --export csv                 # Export OHLCV data
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime, timezone
from typing import Any

import requests

import api
import indicators
import renderer
from alerts import AlertManager, play_sound, send_notification
from portfolio import calculate_portfolio, load_portfolio

# ─── Constants ───────────────────────────────────────────────────────────────

VALID_INTERVALS = {
    "1m", "3m", "5m", "15m", "30m",
    "1h", "2h", "4h", "6h", "8h", "12h",
    "1d", "3d", "1w", "1M",
}

LIVE_REFRESH_SECONDS = 10

INTERVAL_KEYS = {
    "1": "1m", "2": "5m", "3": "15m",
    "4": "1h", "5": "4h", "6": "1d",
}

# ─── Non-blocking key check ─────────────────────────────────────────────────


def _check_key() -> str | None:
    """Return a single key-press character or *None* (non-blocking)."""
    if sys.platform == "win32":
        try:
            import msvcrt
            if msvcrt.kbhit():
                ch = msvcrt.getch()
                return ch.decode("utf-8", errors="ignore")
        except Exception:
            pass
    else:
        try:
            import select
            if select.select([sys.stdin], [], [], 0)[0]:
                return sys.stdin.read(1)
        except Exception:
            pass
    return None


# ─── Indicator helpers ───────────────────────────────────────────────────────


def _build_overlays(
    candles: list[dict[str, Any]],
    indicator_names: list[str],
) -> tuple[dict[str, list[float | None]], list[float | None]]:
    """Parse indicator names and compute overlays + RSI.

    Returns ``(overlay_dict, rsi_values)``.
    """
    closes = [c["close"] for c in candles]
    overlays: dict[str, list[float | None]] = {}
    rsi_vals: list[float | None] = []

    for name in indicator_names:
        low = name.lower().strip()
        if low == "sma":
            overlays["SMA 20"] = indicators.sma(closes, 20)
        elif low == "ema":
            overlays["EMA 20"] = indicators.ema(closes, 20)
        elif low == "bb":
            upper, mid, lower = indicators.bollinger_bands(closes, 20, 2.0)
            overlays["BB Upper"] = upper
            overlays["BB Mid"] = mid
            overlays["BB Lower"] = lower
        elif low == "rsi":
            rsi_vals = indicators.rsi(closes, 14)
    return overlays, rsi_vals


# ─── Export helpers ──────────────────────────────────────────────────────────


def _export_data(
    candles: list[dict[str, Any]],
    fmt: str,
    symbol: str,
    interval: str,
) -> str:
    """Write OHLCV data to a file.  Returns the file path."""
    os.makedirs("exports", exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = f"exports/{symbol}_{interval}_{stamp}"

    if fmt == "json":
        path = base + ".json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(candles, f, indent=2)
    else:
        path = base + ".csv"
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "open_time", "open", "high", "low",
                    "close", "volume", "close_time",
                ],
            )
            writer.writeheader()
            writer.writerows(candles)
    return path


# ─── Mode: Static chart ─────────────────────────────────────────────────────


def static_mode(args: argparse.Namespace) -> None:
    symbol = args.coin.upper()
    candles = api.fetch_ohlcv(symbol, args.interval, args.days)
    if not candles:
        renderer.console.print("[bold red]No data returned.[/]")
        return

    # Heikin-Ashi transform
    display = indicators.to_heikin_ashi(candles) if args.heikin_ashi else candles

    ticker = api.fetch_ticker_24h(symbol)
    fg = api.fetch_fear_greed() if args.fear_greed else None

    # Overlays
    ind_names = [s.strip() for s in args.indicators.split(",")] if args.indicators else []
    overlays, rsi_vals = _build_overlays(candles, ind_names)

    renderer.render_header(symbol, ticker, fear_greed=fg)
    renderer.render_candlestick(display, symbol, args.interval, overlays or None)
    if rsi_vals:
        renderer.render_rsi(rsi_vals)
    renderer.render_volume_bar(candles)
    renderer.console.print()

    # Export
    if args.export:
        path = _export_data(candles, args.export, symbol, args.interval)
        renderer.console.print(f"  [bright_green]Exported to {path}[/]")


# ─── Mode: Live polling ─────────────────────────────────────────────────────


def live_mode(args: argparse.Namespace) -> None:
    symbol = args.coin.upper()
    interval = args.interval
    days = args.days
    use_ha = args.heikin_ashi
    show_fg = args.fear_greed
    ind_names = [s.strip() for s in args.indicators.split(",")] if args.indicators else []

    alert_mgr = AlertManager(above=args.alert_above, below=args.alert_below)

    renderer.console.print(
        f"[bold bright_cyan]>> Live mode[/] | "
        f"[bright_white]{symbol}[/] | "
        f"Refresh every [bright_white]{LIVE_REFRESH_SECONDS}s[/]\n"
    )

    try:
        while True:
            os.system("cls" if os.name == "nt" else "clear")
            try:
                candles = api.fetch_ohlcv(symbol, interval, days)
                display = indicators.to_heikin_ashi(candles) if use_ha else candles
                ticker = api.fetch_ticker_24h(symbol)
                fg = api.fetch_fear_greed() if show_fg else None
                overlays, rsi_vals = _build_overlays(candles, ind_names)

                # Alerts
                alert_msgs = alert_mgr.check(ticker["last_price"]) if alert_mgr.active else []
                for msg in alert_msgs:
                    play_sound()
                    send_notification("Crypto-CLI Alert", msg)

                renderer.render_header(symbol, ticker, fear_greed=fg, alerts_status=alert_msgs)
                renderer.render_candlestick(display, symbol, interval, overlays or None)
                if rsi_vals:
                    renderer.render_rsi(rsi_vals)
                renderer.render_volume_bar(candles)
                if alert_mgr.active:
                    renderer.render_alerts_config(args.alert_above, args.alert_below)
                renderer.render_live_footer(LIVE_REFRESH_SECONDS)

            except requests.exceptions.HTTPError as exc:
                if exc.response is not None and exc.response.status_code == 400:
                    renderer.console.print(
                        f"[bold red]Symbol '{symbol}' is invalid.[/]"
                    )
                    return
                renderer.console.print(f"[yellow]HTTP error, retrying... {exc}[/]")
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout):
                renderer.console.print("[yellow]Network issue, retrying...[/]")

            # Interactive sleep loop
            for _ in range(LIVE_REFRESH_SECONDS * 10):
                key = _check_key()
                if key == "q":
                    renderer.console.print("\n[dim]Bye![/]")
                    return
                elif key == "r":
                    break
                elif key == "h":
                    use_ha = not use_ha
                    break
                elif key == "f":
                    show_fg = not show_fg
                    break
                elif key == "+":
                    days = min(days + 10, 1000)
                    break
                elif key == "-":
                    days = max(days - 10, 5)
                    break
                elif key in INTERVAL_KEYS:
                    interval = INTERVAL_KEYS[key]
                    break
                time.sleep(0.1)

    except KeyboardInterrupt:
        renderer.console.print("\n[dim]Live mode stopped.[/]")


# ─── Mode: WebSocket real-time ───────────────────────────────────────────────


def websocket_mode(args: argparse.Namespace) -> None:
    symbol = args.coin.upper()
    interval = args.interval
    days = args.days
    use_ha = args.heikin_ashi
    ind_names = [s.strip() for s in args.indicators.split(",")] if args.indicators else []

    alert_mgr = AlertManager(above=args.alert_above, below=args.alert_below)

    # Shared state updated by WS thread
    ws_price: dict[str, float] = {"value": 0.0}

    def on_ticker(price: float) -> None:
        ws_price["value"] = price

    try:
        ws = api.BinanceWebSocket(
            symbol, interval,
            on_ticker=on_ticker,
        )
        ws.start()
    except RuntimeError as exc:
        renderer.console.print(f"[bold red]{exc}[/]")
        return

    renderer.console.print(
        f"[bold bright_cyan]>> WebSocket mode[/] | "
        f"[bright_white]{symbol}[/] | Real-time\n"
    )

    try:
        while True:
            os.system("cls" if os.name == "nt" else "clear")
            try:
                candles = api.fetch_ohlcv(symbol, interval, days)
                display = indicators.to_heikin_ashi(candles) if use_ha else candles
                ticker = api.fetch_ticker_24h(symbol)

                # Overlay WS price if available
                if ws_price["value"] > 0:
                    ticker["last_price"] = ws_price["value"]

                fg = api.fetch_fear_greed() if args.fear_greed else None
                overlays, rsi_vals = _build_overlays(candles, ind_names)

                alert_msgs = alert_mgr.check(ticker["last_price"]) if alert_mgr.active else []
                for msg in alert_msgs:
                    play_sound()
                    send_notification("Crypto-CLI Alert", msg)

                renderer.render_header(
                    symbol, ticker, fear_greed=fg,
                    alerts_status=alert_msgs, ws_active=True,
                )
                renderer.render_candlestick(display, symbol, interval, overlays or None)
                if rsi_vals:
                    renderer.render_rsi(rsi_vals)
                renderer.render_volume_bar(candles)
                if alert_mgr.active:
                    renderer.render_alerts_config(args.alert_above, args.alert_below)
                renderer.render_live_footer(5)

            except Exception:
                renderer.console.print("[yellow]Refreshing...[/]")

            for _ in range(50):  # 5 second refresh
                key = _check_key()
                if key == "q":
                    ws.stop()
                    renderer.console.print("\n[dim]Bye![/]")
                    return
                elif key == "r":
                    break
                elif key == "h":
                    use_ha = not use_ha
                    break
                time.sleep(0.1)

    except KeyboardInterrupt:
        ws.stop()
        renderer.console.print("\n[dim]WebSocket stopped.[/]")


# ─── Mode: Watchlist ─────────────────────────────────────────────────────────


def watchlist_mode(args: argparse.Namespace) -> None:
    coins = [c.strip().upper() for c in args.watchlist.split(",")]
    symbols = [c + "USDT" if not c.endswith("USDT") else c for c in coins]

    def render_once() -> None:
        tickers = api.fetch_multiple_tickers(symbols)
        fg = api.fetch_fear_greed() if args.fear_greed else None
        if fg:
            v = fg["value"]
            style = renderer._fg_color(v)
            renderer.console.print(
                f"\n  [bold]Fear & Greed:[/]  [{style}]{v} - {fg['label']}[/]\n"
            )
        renderer.render_watchlist(tickers)

    if not args.live:
        render_once()
        return

    try:
        while True:
            os.system("cls" if os.name == "nt" else "clear")
            render_once()
            renderer.render_live_footer(LIVE_REFRESH_SECONDS, interactive=False)
            time.sleep(LIVE_REFRESH_SECONDS)
    except KeyboardInterrupt:
        renderer.console.print("\n[dim]Bye![/]")


# ─── Mode: Market Overview ──────────────────────────────────────────────────


def market_mode(args: argparse.Namespace) -> None:
    renderer.console.print("[dim]Fetching market data...[/]")
    all_tickers = api.fetch_all_tickers()

    fg = api.fetch_fear_greed()
    if fg:
        v = fg["value"]
        style = renderer._fg_color(v)
        renderer.console.print(
            f"\n  [bold]Market Sentiment (Fear & Greed):[/]  "
            f"[{style}]{v} - {fg['label']}[/]\n"
        )

    renderer.render_market_overview(all_tickers, top_n=15)
    renderer.console.print()


# ─── Mode: Portfolio ─────────────────────────────────────────────────────────


def portfolio_mode(args: argparse.Namespace) -> None:
    try:
        holdings = load_portfolio(args.portfolio)
    except (FileNotFoundError, ValueError) as exc:
        renderer.console.print(f"[bold red]{exc}[/]")
        return

    symbols = [h["coin"].upper() for h in holdings]
    tickers = api.fetch_multiple_tickers(symbols)
    rows = calculate_portfolio(holdings, tickers)
    renderer.render_portfolio(rows)
    renderer.console.print()


# ─── Mode: Comparison ───────────────────────────────────────────────────────


def compare_mode(args: argparse.Namespace) -> None:
    symbols = [s.upper() for s in args.compare]
    if len(symbols) < 2:
        renderer.console.print("[bold red]Provide at least 2 symbols to compare.[/]")
        return

    datasets: dict[str, list[dict[str, Any]]] = {}
    for sym in symbols:
        try:
            candles = api.fetch_ohlcv(sym, args.interval, args.days)
            datasets[sym] = candles
        except Exception:
            renderer.console.print(f"[yellow]Could not fetch {sym}, skipping.[/]")

    if len(datasets) < 2:
        renderer.console.print("[bold red]Need at least 2 valid symbols.[/]")
        return

    renderer.render_comparison(datasets, args.interval)
    renderer.console.print()


# ─── CLI Parser ──────────────────────────────────────────────────────────────


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="crypto-cli",
        description="Crypto-CLI Candlestick Ticker -- terminal crypto dashboard",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python main.py --coin BTCUSDT --days 30\n"
            "  python main.py --coin ETHUSDT --days 50 --indicators sma,rsi\n"
            "  python main.py --live --fear-greed\n"
            "  python main.py --ws --coin BTCUSDT\n"
            "  python main.py --watchlist BTC,ETH,SOL,BNB --live\n"
            "  python main.py --market\n"
            "  python main.py --portfolio portfolio_example.json\n"
            "  python main.py --compare BTCUSDT ETHUSDT SOLUSDT\n"
            "  python main.py --export csv --coin BTCUSDT --days 90\n"
            "  python main.py --live --alert-above 70000 --alert-below 58000\n"
        ),
    )

    # ── Core options ─────────────────────────────────────────────────────
    core = p.add_argument_group("Core")
    core.add_argument("--coin", default="BTCUSDT", help="Trading pair (default: BTCUSDT)")
    core.add_argument("--days", type=int, default=30, help="Number of candles (default: 30, max: 1000)")
    core.add_argument(
        "--interval", default="1d",
        help="Candle interval: 1m,5m,15m,1h,4h,1d,1w,1M (default: 1d)",
    )

    # ── Mode selectors ───────────────────────────────────────────────────
    modes = p.add_argument_group("Modes")
    modes.add_argument("--live", action="store_true", help="Auto-refresh dashboard")
    modes.add_argument("--ws", action="store_true", help="WebSocket real-time mode")
    modes.add_argument("--watchlist", type=str, help="Comma-separated coins (e.g. BTC,ETH,SOL)")
    modes.add_argument("--market", action="store_true", help="Show top gainers & losers")
    modes.add_argument("--portfolio", type=str, help="Path to portfolio JSON file")
    modes.add_argument("--compare", nargs="+", help="Symbols to compare (e.g. BTCUSDT ETHUSDT)")

    # ── Analysis ─────────────────────────────────────────────────────────
    analysis = p.add_argument_group("Analysis")
    analysis.add_argument(
        "--indicators", type=str,
        help="Comma-separated indicators: sma,ema,rsi,bb (e.g. sma,rsi)",
    )
    analysis.add_argument("--heikin-ashi", action="store_true", help="Use Heikin-Ashi candles")
    analysis.add_argument("--fear-greed", action="store_true", help="Show Fear & Greed Index")

    # ── Alerts ───────────────────────────────────────────────────────────
    alerts = p.add_argument_group("Alerts")
    alerts.add_argument("--alert-above", type=float, help="Alert when price goes above")
    alerts.add_argument("--alert-below", type=float, help="Alert when price drops below")

    # ── Export ───────────────────────────────────────────────────────────
    export = p.add_argument_group("Export")
    export.add_argument("--export", choices=["csv", "json"], help="Export OHLCV data")

    return p


# ─── Main ────────────────────────────────────────────────────────────────────


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    # Validate interval
    if args.interval not in VALID_INTERVALS:
        renderer.console.print(
            f"[bold red]Invalid interval '{args.interval}'.[/]\n"
            f"  Valid: [cyan]{', '.join(sorted(VALID_INTERVALS))}[/]"
        )
        sys.exit(1)

    try:
        if args.market:
            market_mode(args)
        elif args.watchlist:
            watchlist_mode(args)
        elif args.portfolio:
            portfolio_mode(args)
        elif args.compare:
            compare_mode(args)
        elif args.ws:
            websocket_mode(args)
        elif args.live:
            live_mode(args)
        else:
            static_mode(args)
    except requests.exceptions.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 400:
            renderer.console.print(
                f"[bold red]Invalid symbol or request.[/]\n"
                f"  [dim]Try pairs like BTCUSDT, ETHUSDT, SOLUSDT[/]"
            )
        else:
            renderer.console.print(f"[bold red]HTTP error: {exc}[/]")
        sys.exit(1)
    except requests.exceptions.ConnectionError:
        renderer.console.print("[bold red]Cannot reach Binance API. Check your connection.[/]")
        sys.exit(1)
    except requests.exceptions.Timeout:
        renderer.console.print("[bold red]Request timed out.[/]")
        sys.exit(1)
    except KeyboardInterrupt:
        renderer.console.print("\n[dim]Bye![/]")


if __name__ == "__main__":
    main()
