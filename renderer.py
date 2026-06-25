"""
Terminal rendering engine — all visual output lives here.

Uses **rich** for styled panels/tables and **plotext** for charts.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from typing import Any

import plotext as plt
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

# ─── Force UTF-8 on Windows legacy consoles ──────────────────────────────────
if sys.platform == "win32":
    for _name in ("stdout", "stderr"):
        _stream = getattr(sys, _name)
        if hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

console = Console(force_terminal=True)

# ─── Formatting helpers ─────────────────────────────────────────────────────


def _fp(value: float) -> str:
    """Auto-format price to sensible decimal places."""
    if value >= 100:
        return f"{value:,.2f}"
    if value >= 1:
        return f"{value:,.4f}"
    return f"{value:,.8f}"


def _pct_style(pct: float) -> str:
    if pct > 0:
        return "bold bright_green"
    if pct < 0:
        return "bold red"
    return "dim white"


def _arrow(pct: float) -> str:
    if pct > 0:
        return "^"
    if pct < 0:
        return "v"
    return "-"


def _fg_color(value: int) -> str:
    """Color for Fear & Greed index value."""
    if value <= 25:
        return "bold red"
    if value <= 45:
        return "bold bright_red"
    if value <= 55:
        return "bold yellow"
    if value <= 75:
        return "bold bright_green"
    return "bold green"


def _term_size() -> tuple[int, int]:
    try:
        return os.get_terminal_size()
    except OSError:
        return 120, 40


# ─── Header Panel ───────────────────────────────────────────────────────────


def render_header(
    symbol: str,
    ticker: dict[str, Any],
    fear_greed: dict[str, Any] | None = None,
    alerts_status: list[str] | None = None,
    ws_active: bool = False,
) -> None:
    """Rich panel with price, 24h stats, and optional Fear & Greed."""
    pct = ticker["price_change_pct"]

    title = Text()
    title.append("[BTC] ", style="bold yellow")
    title.append("CRYPTO-CLI CANDLESTICK TICKER", style="bold bright_white")
    if ws_active:
        title.append("  LIVE", style="bold bright_red on black")

    # Left column — price
    price_line = Text()
    price_line.append(f"  {symbol}  ", style="bold cyan")
    price_line.append(f"{_fp(ticker['last_price'])} ", style="bold bright_white")
    price_line.append(f"{_arrow(pct)} {pct:+.2f}%", style=_pct_style(pct))

    # Right column — stats grid
    stats = Table.grid(padding=(0, 3))
    stats.add_column(justify="right", style="dim")
    stats.add_column(justify="left")
    stats.add_row("24h High", f"[bright_green]{_fp(ticker['high_24h'])}[/]")
    stats.add_row("24h Low", f"[red]{_fp(ticker['low_24h'])}[/]")
    stats.add_row("24h Volume", f"[bright_cyan]{ticker['volume_24h']:,.2f}[/]")
    stats.add_row("Quote Vol", f"[bright_cyan]${ticker['quote_volume_24h']:,.0f}[/]")

    if fear_greed:
        fg_val = fear_greed["value"]
        stats.add_row(
            "Fear/Greed",
            f"[{_fg_color(fg_val)}]{fg_val} - {fear_greed['label']}[/]",
        )

    inner = Table.grid(padding=(0, 4))
    inner.add_column(justify="center", ratio=1)
    inner.add_column(justify="center", ratio=1)
    inner.add_row(price_line, stats)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    console.print(
        Panel(
            inner,
            title=title,
            subtitle=f"[dim]Updated {now} UTC[/]",
            border_style="bright_blue",
            padding=(1, 2),
        )
    )

    # Alert banners
    if alerts_status:
        for msg in alerts_status:
            console.print(f"  [bold bright_red on yellow] !! {msg} !! [/]")


# ─── Candlestick Chart ──────────────────────────────────────────────────────


def render_candlestick(
    candles: list[dict[str, Any]],
    symbol: str,
    interval: str,
    indicator_overlays: dict[str, list[float | None]] | None = None,
) -> None:
    """Candlestick chart with optional indicator overlays."""
    opens = [c["open"] for c in candles]
    highs = [c["high"] for c in candles]
    lows = [c["low"] for c in candles]
    closes = [c["close"] for c in candles]

    dates = []
    for c in candles:
        ts = c["open_time"] / 1000
        dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        dates.append(dt.strftime("%d/%m/%Y"))

    plt.clear_figure()
    plt.clear_data()
    plt.clear_color()
    plt.date_form("d/m/Y")

    cols, rows = _term_size()
    plt.plotsize(max(cols - 4, 60), max(rows - 22, 12))

    plt.candlestick(
        dates,
        {"Open": opens, "Close": closes, "High": highs, "Low": lows},
    )

    # Overlay indicators
    _colors = {
        "SMA 20": "yellow",
        "EMA 20": "cyan+",
        "BB Upper": "magenta+",
        "BB Lower": "magenta+",
        "BB Mid": "magenta",
    }
    if indicator_overlays:
        for label, values in indicator_overlays.items():
            valid_idx = [i for i, v in enumerate(values) if v is not None]
            if not valid_idx:
                continue
            vd = [dates[i] for i in valid_idx]
            vv = [values[i] for i in valid_idx]
            plt.plot(vd, vv, label=label, color=_colors.get(label, "white"))

    plt.title(f"{symbol}  |  {interval}  |  {len(candles)} candles")
    plt.xlabel("Date")
    plt.ylabel("Price")
    plt.theme("dark")
    plt.show()


# ─── RSI Gauge ───────────────────────────────────────────────────────────────


def render_rsi(rsi_values: list[float | None]) -> None:
    """Compact RSI gauge rendered with rich."""
    # Take last valid RSI value
    val = None
    for v in reversed(rsi_values):
        if v is not None:
            val = v
            break
    if val is None:
        return

    bar_width = 40
    filled = int(val / 100 * bar_width)
    if val < 30:
        color = "bright_green"
        label = "Oversold"
    elif val > 70:
        color = "bright_red"
        label = "Overbought"
    else:
        color = "bright_yellow"
        label = "Neutral"

    bar = "=" * filled + "-" * (bar_width - filled)
    console.print(
        f"  [bold]RSI(14)[/]  [{color}]{val:5.1f}[/]  "
        f"[{color}][{bar}][/]  [{color}]{label}[/]"
    )


# ─── Volume Bars ─────────────────────────────────────────────────────────────


def render_volume_bar(candles: list[dict[str, Any]]) -> None:
    """Mini volume distribution for the last 10 candles."""
    if not candles:
        return
    vols = [c["volume"] for c in candles]
    max_vol = max(vols) if vols else 1
    bar_w = 30

    console.print()
    console.print(
        f"  [bold bright_white]Volume Distribution[/]"
        f"  [dim](last {len(candles)} candles)[/]"
    )

    for c in candles[-10:]:
        ts = c["open_time"] / 1000
        dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        label = dt.strftime("%m/%d %H:%M")
        filled = int((c["volume"] / max_vol) * bar_w) if max_vol else 0
        color = "bright_green" if c["close"] >= c["open"] else "red"
        bar = "#" * filled + "." * (bar_w - filled)
        console.print(
            f"  [dim]{label}[/]  [{color}]{bar}[/]  [dim]{c['volume']:,.2f}[/]"
        )


# ─── Watchlist Table ─────────────────────────────────────────────────────────


def render_watchlist(tickers: dict[str, dict[str, Any]]) -> None:
    """Multi-coin watchlist table."""
    table = Table(
        title="[bold bright_white]Watchlist[/]",
        border_style="bright_blue",
        show_lines=True,
        padding=(0, 1),
    )
    table.add_column("Coin", style="bold cyan", justify="center")
    table.add_column("Price", justify="right")
    table.add_column("24h %", justify="right")
    table.add_column("Volume", justify="right")
    table.add_column("Trend", justify="center")

    for sym in sorted(tickers):
        t = tickers[sym]
        pct = t["price_change_pct"]
        sparkline = _mini_spark(pct)
        table.add_row(
            sym,
            f"[bright_white]{_fp(t['last_price'])}[/]",
            f"[{_pct_style(pct)}]{_arrow(pct)} {pct:+.2f}%[/]",
            f"[dim]{t['volume_24h']:,.2f}[/]",
            sparkline,
        )
    console.print(table)


def _mini_spark(pct: float) -> str:
    """Tiny trend indicator."""
    if pct > 3:
        return "[bright_green]///[/]"
    if pct > 0:
        return "[bright_green]//[/]"
    if pct > -3:
        return "[red]\\\\[/]"
    return "[red]\\\\\\[/]"


# ─── Market Overview ─────────────────────────────────────────────────────────


def render_market_overview(all_tickers: list[dict[str, Any]], top_n: int = 10) -> None:
    """Top gainers and losers from USDT pairs."""
    usdt = [t for t in all_tickers if t["symbol"].endswith("USDT")]
    usdt.sort(key=lambda x: x["price_change_pct"], reverse=True)

    gainers = usdt[:top_n]
    losers = list(reversed(usdt[-top_n:]))

    grid = Table.grid(padding=(0, 3))
    grid.add_column(ratio=1)
    grid.add_column(ratio=1)

    # Gainers table
    gt = Table(
        title="[bold bright_green]Top Gainers[/]",
        border_style="green",
        show_lines=False,
    )
    gt.add_column("#", style="dim", width=3)
    gt.add_column("Coin", style="bold cyan")
    gt.add_column("Price", justify="right")
    gt.add_column("Change", justify="right")

    for i, t in enumerate(gainers, 1):
        pct = t["price_change_pct"]
        gt.add_row(
            str(i),
            t["symbol"],
            f"[bright_white]{_fp(t['last_price'])}[/]",
            f"[bright_green]^ {pct:+.2f}%[/]",
        )

    # Losers table
    lt = Table(
        title="[bold red]Top Losers[/]",
        border_style="red",
        show_lines=False,
    )
    lt.add_column("#", style="dim", width=3)
    lt.add_column("Coin", style="bold cyan")
    lt.add_column("Price", justify="right")
    lt.add_column("Change", justify="right")

    for i, t in enumerate(losers, 1):
        pct = t["price_change_pct"]
        lt.add_row(
            str(i),
            t["symbol"],
            f"[bright_white]{_fp(t['last_price'])}[/]",
            f"[red]v {pct:+.2f}%[/]",
        )

    grid.add_row(gt, lt)
    console.print()
    console.print(grid)


# ─── Comparison Chart ────────────────────────────────────────────────────────


def render_comparison(
    datasets: dict[str, list[dict[str, Any]]],
    interval: str,
) -> None:
    """Normalized percentage-change chart for multiple coins."""
    plt.clear_figure()
    plt.clear_data()
    plt.clear_color()
    plt.date_form("d/m/Y")

    cols, rows = _term_size()
    plt.plotsize(max(cols - 4, 60), max(rows - 16, 12))

    colors = ["cyan+", "yellow+", "magenta+", "green+", "red+", "blue+"]

    for idx, (symbol, candles) in enumerate(datasets.items()):
        if not candles:
            continue
        base = candles[0]["close"]
        pcts = [((c["close"] / base) - 1) * 100 for c in candles]
        dates = []
        for c in candles:
            ts = c["open_time"] / 1000
            dt = datetime.fromtimestamp(ts, tz=timezone.utc)
            dates.append(dt.strftime("%d/%m/%Y"))
        color = colors[idx % len(colors)]
        plt.plot(dates, pcts, label=symbol, color=color)

    plt.title("Coin Comparison (% Change)")
    plt.xlabel("Date")
    plt.ylabel("% Change")
    plt.theme("dark")
    plt.show()


# ─── Portfolio Table ─────────────────────────────────────────────────────────


def render_portfolio(rows: list[dict[str, Any]]) -> None:
    """Rich table showing portfolio holdings and P/L."""
    table = Table(
        title="[bold bright_white]Portfolio Summary[/]",
        border_style="bright_blue",
        show_lines=True,
    )
    table.add_column("Coin", style="bold cyan", justify="center")
    table.add_column("Amount", justify="right")
    table.add_column("Buy Price", justify="right")
    table.add_column("Cur. Price", justify="right")
    table.add_column("Cost", justify="right")
    table.add_column("Value", justify="right")
    table.add_column("P/L", justify="right")
    table.add_column("P/L %", justify="right")

    total_cost = 0.0
    total_value = 0.0

    for r in rows:
        pnl_style = _pct_style(r["pnl"])
        table.add_row(
            r["symbol"],
            f"{r['amount']:.4f}",
            f"${_fp(r['buy_price'])}",
            f"${_fp(r['current_price'])}",
            f"${r['cost']:,.2f}",
            f"${r['value']:,.2f}",
            f"[{pnl_style}]${r['pnl']:+,.2f}[/]",
            f"[{pnl_style}]{r['pnl_pct']:+.2f}%[/]",
        )
        total_cost += r["cost"]
        total_value += r["value"]

    total_pnl = total_value - total_cost
    total_pct = (total_pnl / total_cost * 100) if total_cost else 0
    ts = _pct_style(total_pnl)
    table.add_row(
        "[bold]TOTAL[/]", "", "", "",
        f"[bold]${total_cost:,.2f}[/]",
        f"[bold]${total_value:,.2f}[/]",
        f"[bold {ts}]${total_pnl:+,.2f}[/]",
        f"[bold {ts}]{total_pct:+.2f}%[/]",
    )

    console.print()
    console.print(table)


# ─── Alert Status Line ──────────────────────────────────────────────────────


def render_alerts_config(above: float | None, below: float | None) -> None:
    """Show active alert thresholds."""
    parts = []
    if above is not None:
        parts.append(f"[bright_green]Above {_fp(above)}[/]")
    if below is not None:
        parts.append(f"[red]Below {_fp(below)}[/]")
    if parts:
        console.print(f"  [bold]Alerts:[/]  {' | '.join(parts)}")


# ─── Live Mode Footer ───────────────────────────────────────────────────────


def render_live_footer(refresh_sec: int, interactive: bool = True) -> None:
    """Help bar at the bottom of live mode."""
    if interactive:
        console.print(
            f"\n  [dim]Refresh {refresh_sec}s[/]  "
            "[dim]Keys:[/] "
            "[bright_cyan]q[/][dim]=Quit[/]  "
            "[bright_cyan]r[/][dim]=Refresh[/]  "
            "[bright_cyan]h[/][dim]=Heikin-Ashi[/]  "
            "[bright_cyan]f[/][dim]=Fear/Greed[/]  "
            "[bright_cyan]+/-[/][dim]=Candles[/]  "
            "[bright_cyan]1-6[/][dim]=Interval[/]"
        )
    else:
        console.print(
            f"\n  [dim]Refreshing every {refresh_sec}s... Ctrl+C to quit[/]"
        )
