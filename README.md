<p align="center">
  <h1 align="center">Crypto-CLI Candlestick Ticker</h1>
  <p align="center">
    <strong>Feature-rich terminal cryptocurrency dashboard</strong><br>
    Real-time OHLCV from Binance &bull; Candlestick charts &bull; Technical indicators &bull; Portfolio tracker &bull; Zero API keys
  </p>
  <p align="center">
    <img src="https://img.shields.io/badge/python-3.10+-blue?logo=python&logoColor=white" alt="Python 3.10+">
    <img src="https://img.shields.io/badge/API-Binance_Public-F0B90B?logo=binance&logoColor=white" alt="Binance API">
    <img src="https://img.shields.io/badge/license-MIT-green" alt="MIT License">
    <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey" alt="Platform">
  </p>
</p>

---

## Screenshots

<!-- Replace with actual terminal screenshots -->
<p align="center">
  <img src="./screenshots/chart.png" alt="Candlestick Chart with Indicators" width="900">
</p>

> _BTCUSDT daily candles with SMA/EMA overlay, Bollinger Bands, RSI gauge, and Fear & Greed Index._

---

## Features

### Core Dashboard
| Feature | Description |
|---------|-------------|
| **Candlestick Charts** | Full OHLCV candlestick rendering in the terminal via `plotext` |
| **24h Market Stats** | Live price, high/low, volume, and percentage change in a styled panel |
| **Volume Bars** | Visual volume distribution for recent candles |
| **Fear & Greed Index** | Market sentiment from alternative.me integrated into the header |

### Technical Analysis
| Feature | Description |
|---------|-------------|
| **SMA / EMA** | Simple and Exponential Moving Average overlays on the chart |
| **RSI** | Relative Strength Index with color-coded gauge (Oversold/Neutral/Overbought) |
| **Bollinger Bands** | Upper, middle, and lower bands overlaid on the candlestick chart |
| **Heikin-Ashi** | Noise-filtered Heikin-Ashi candle transformation |

### Live & Real-Time
| Feature | Description |
|---------|-------------|
| **Live Polling** | Auto-refreshing dashboard with `--live` (10-second intervals) |
| **WebSocket Stream** | Real-time price via Binance WebSocket with `--ws` |
| **Interactive Keys** | Change coin, interval, toggle indicators on-the-fly during live mode |

### Multi-Coin Tools
| Feature | Description |
|---------|-------------|
| **Watchlist** | Track multiple coins in a single table with trend indicators |
| **Market Overview** | Top 15 gainers and losers across all USDT pairs |
| **Coin Comparison** | Normalized % change chart for side-by-side comparison |

### Portfolio & Alerts
| Feature | Description |
|---------|-------------|
| **Portfolio Tracker** | Load holdings from JSON, see cost/value/P&L per coin and total |
| **Price Alerts** | Set upper/lower thresholds with sound beep and desktop notification |
| **Data Export** | Export OHLCV data to CSV or JSON |

---

## Quick Start

### Prerequisites

- **Python 3.10+**
- Internet connection (Binance Public API)

### Installation

```bash
git clone https://github.com/<your-username>/crypto-cli-candlestick-ticker.git
cd crypto-cli-candlestick-ticker
pip install -r requirements.txt
```

---

## Usage

### Basic Chart

```bash
# Default: BTCUSDT, 30 daily candles
python main.py

# Ethereum, 50 candles, 4-hour interval
python main.py --coin ETHUSDT --days 50 --interval 4h
```

### Technical Indicators

```bash
# SMA + EMA overlay
python main.py --coin BTCUSDT --indicators sma,ema

# Bollinger Bands + RSI gauge
python main.py --coin ETHUSDT --indicators bb,rsi

# All indicators + Heikin-Ashi candles + Fear & Greed
python main.py --coin BTCUSDT --indicators sma,ema,bb,rsi --heikin-ashi --fear-greed
```

### Live & WebSocket

```bash
# Live auto-refresh (10s interval)
python main.py --live --fear-greed

# WebSocket real-time (price updates via WS)
python main.py --ws --coin BTCUSDT

# Live with price alerts
python main.py --live --alert-above 70000 --alert-below 58000
```

**Interactive keys in live mode:**

| Key | Action |
|-----|--------|
| `q` | Quit |
| `r` | Force refresh |
| `h` | Toggle Heikin-Ashi |
| `f` | Toggle Fear & Greed |
| `+` / `-` | More / fewer candles |
| `1`-`6` | Change interval (1m / 5m / 15m / 1h / 4h / 1d) |

### Watchlist

```bash
# Multi-coin watchlist (auto-appends USDT)
python main.py --watchlist BTC,ETH,SOL,BNB

# Watchlist with live refresh
python main.py --watchlist BTC,ETH,SOL,BNB,DOGE --live
```

### Market Overview

```bash
# Top 15 gainers & losers with Fear & Greed
python main.py --market
```

### Portfolio Tracker

```bash
# Using the example portfolio
python main.py --portfolio portfolio_example.json
```

Create your own `portfolio.json`:

```json
{
  "holdings": [
    { "coin": "BTCUSDT", "amount": 0.5, "buy_price": 45000 },
    { "coin": "ETHUSDT", "amount": 10,  "buy_price": 2800 }
  ]
}
```

### Coin Comparison

```bash
# Normalized % change comparison
python main.py --compare BTCUSDT ETHUSDT SOLUSDT --days 30
```

### Data Export

```bash
# Export to CSV
python main.py --export csv --coin BTCUSDT --days 90

# Export to JSON
python main.py --export json --coin ETHUSDT --days 365
```

---

## CLI Reference

```
usage: crypto-cli [-h] [--coin COIN] [--days DAYS] [--interval INTERVAL]
                  [--live] [--ws] [--watchlist WATCHLIST] [--market]
                  [--portfolio PORTFOLIO] [--compare COMPARE [COMPARE ...]]
                  [--indicators INDICATORS] [--heikin-ashi] [--fear-greed]
                  [--alert-above ALERT_ABOVE] [--alert-below ALERT_BELOW]
                  [--export {csv,json}]
```

| Argument | Type | Default | Description |
|----------|------|---------|-------------|
| `--coin` | str | `BTCUSDT` | Binance trading pair |
| `--days` | int | `30` | Number of candles (max 1000) |
| `--interval` | str | `1d` | Candle interval |
| `--live` | flag | — | Auto-refresh mode |
| `--ws` | flag | — | WebSocket real-time |
| `--watchlist` | str | — | Comma-separated coins |
| `--market` | flag | — | Top gainers/losers |
| `--portfolio` | str | — | Path to portfolio JSON |
| `--compare` | str[] | — | Symbols to compare |
| `--indicators` | str | — | Indicators: `sma,ema,rsi,bb` |
| `--heikin-ashi` | flag | — | Heikin-Ashi candles |
| `--fear-greed` | flag | — | Fear & Greed Index |
| `--alert-above` | float | — | Upper price alert |
| `--alert-below` | float | — | Lower price alert |
| `--export` | str | — | Export format: `csv` or `json` |

### Supported Intervals

| Minutes | Hours | Days/Weeks |
|---------|-------|------------|
| `1m` `3m` `5m` `15m` `30m` | `1h` `2h` `4h` `6h` `8h` `12h` | `1d` `3d` `1w` `1M` |

---

## Project Structure

```
crypto-cli-candlestick-ticker/
├── main.py                  # CLI entry point & mode orchestration
├── api.py                   # Binance REST API + WebSocket + Fear & Greed
├── indicators.py            # SMA, EMA, RSI, Bollinger Bands, Heikin-Ashi
├── renderer.py              # Terminal rendering engine (rich + plotext)
├── alerts.py                # Price alerts, sound & desktop notifications
├── portfolio.py             # Portfolio loader & P/L calculator
├── portfolio_example.json   # Example portfolio file
├── requirements.txt         # Python dependencies
├── .gitignore               # Git ignore rules
└── README.md                # This file
```

### Architecture

```
                         ┌──────────────────────┐
                         │   CLI (argparse)      │
                         │ 7 modes, 16 flags     │
                         └──────────┬───────────┘
                                    │
              ┌─────────────────────┼─────────────────────┐
              │                     │                     │
     ┌────────▼────────┐  ┌────────▼────────┐  ┌────────▼────────┐
     │    api.py        │  │ indicators.py   │  │   alerts.py     │
     │ REST + WebSocket │  │ SMA/EMA/RSI/BB  │  │ Sound + Toast   │
     │ Fear & Greed     │  │ Heikin-Ashi     │  │ Threshold Mgr   │
     └────────┬─────────┘  └────────┬────────┘  └────────┬────────┘
              │                     │                     │
              └─────────────────────┼─────────────────────┘
                                    │
                         ┌──────────▼───────────┐
                         │    renderer.py        │
                         │ Header | Chart        │
                         │ Watchlist | Portfolio  │
                         │ Market | Comparison   │
                         │ RSI Gauge | Volume    │
                         └──────────────────────┘
```

---

## Dependencies

| Package | Purpose |
|---------|---------|
| [requests](https://pypi.org/project/requests/) | HTTP client for Binance REST API |
| [plotext](https://pypi.org/project/plotext/) | Terminal candlestick & line charts |
| [rich](https://pypi.org/project/rich/) | Styled panels, tables & colors |
| [websocket-client](https://pypi.org/project/websocket-client/) | Binance WebSocket streaming |

---

## Contributing

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

<p align="center">
  <sub>Built with passion for crypto traders and terminal enthusiasts.</sub><br>
  <sub>Data provided by <a href="https://www.binance.com">Binance</a> Public API &bull; Sentiment by <a href="https://alternative.me/crypto/fear-and-greed-index/">Alternative.me</a></sub>
</p>
