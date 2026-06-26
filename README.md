# PaperTrader Pro

> **A self-contained algorithmic paper trading platform**  
> 12 strategies · Real-time WebSocket dashboard · Monte Carlo simulation · Auto-trader

[![Python](https://img.shields.io/badge/Python-3.10%2B-00f0ff?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-black?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com)
[![License](https://img.shields.io/badge/License-MIT-00f0ff?style=flat-square)](LICENSE)

---

## Overview

PaperTrader Pro simulates a complete stock market ecosystem on your local machine. It generates realistic price data for 25 major stocks (AAPL, NVDA, MSFT, GOOGL, AMZN, etc.) with volatility clustering, bid-ask spreads, and order book depth — then lets you trade against it using a professional-grade order management system.

The platform is fully automated: an **ensemble of 12 trading strategies** votes on every symbol, a consensus engine scores the signals, and an aggressive **auto-trader** executes positions in real time. All of this runs in a single Python process with a pure-black neon Web UI.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Web UI (port 8765)                    │
│  ┌──────────┐  ┌──────────────────┐  ┌──────────────────┐   │
│  │  Sidebar  │  │   Main Content   │  │   Trade Log      │   │
│  │ Account   │  │  ┌────────────┐  │  │   (real-time     │   │
│  │ Perf      │  │  │Equity Chart│  │  │    scroll)       │   │
│  │ Auto-     │  │  ├────────────┤  │  └──────────────────┘   │
│  │ Trader    │  │  │Price Chart │  │                          │
│  │ Controls  │  │  ├────────────┤  │                          │
│  └──────────┘  │  │Positions   │  │                          │
│                │  │Orders      │  │                          │
│                │  │Trades      │  │                          │
│                │  │Market Tbl  │  │                          │
│                │  └────────────┘  │                          │
│                └──────────────────┘                          │
└───────────────────────┬─────────────────────────────────────┘
                        │ WebSocket + REST
┌───────────────────────┴─────────────────────────────────────┐
│                    FastAPI Backend                            │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌───────────────┐  │
│  │ Market   │ │ Portfolio│ │ Orders   │ │ Strategy      │  │
│  │ Engine   │←┤Manager   │←┤ Manager  │←┤ Engine        │  │
│  │          │ │          │ │          │ │ (12 strats)   │  │
│  └────┬─────┘ └────┬─────┘ └────┬─────┘ └───────┬───────┘  │
│       │            │            │                │          │
│  ┌────┴─────┐ ┌────┴─────┐ ┌───┴─────┐  ┌───────┴───────┐  │
│  │Random    │ │ P&L/Cash │ │Market/  │  │ Consensus     │  │
│  │Walk +    │ │ Margin   │ │Limit/   │  │ Voting +      │  │
│  │Volatility│ │ Risk     │ │Stop/OCO │  │ Confidence    │  │
│  └──────────┘ └──────────┘ └─────────┘  └───────────────┘  │
│                                                              │
│  ┌──────────┐ ┌──────────┐ ┌──────────────┐                │
│  │Analytics │ │ Backtest │ │ Risk Manager │                │
│  │Sharpe    │ │ Historic  │ │ Kelly / VaR  │                │
│  │Sortino   │ │ Monte C. │ │ Drawdown     │                │
│  │Calmar    │ │ Walk-Fwd │ │ Position Sizing│              │
│  └──────────┘ └──────────┘ └──────────────┘                │
└─────────────────────────────────────────────────────────────┘
```

### Data Flow

1. **Market Engine** ticks every ~17ms (60x real-time), updating prices via stochastic differential equation with volatility clustering
2. **Strategy Engine** evaluates all 12 strategies on every symbol, producing BUY/SELL/HOLD signals with confidence scores
3. **Consensus Engine** aggregates signals across strategies using weighted voting to produce a single action
4. **Auto-Trader** (background asyncio task) evaluates consensus signals and places bracket orders (entry + stop-loss + take-profit)
5. **Order Manager** processes orders against the simulated order book, executing trades at bid/ask with configurable slippage
6. **Portfolio Manager** tracks positions, P&L, buying power, margin requirements, and equity curve
7. **WebSocket** pushes live updates to the browser every second

---

## Features

| Category | Details |
|----------|---------|
| **Market Simulation** | 25 stocks with GBM price paths, volatility clustering, bid/ask spreads, order book depth, volume |
| **Order Types** | Market, Limit, Stop, Stop-Limit, Trailing Stop, OCO (One-Cancels-Other), Bracket (entry + TP + SL) |
| **Portfolio** | Cash, margin, buying power, P&L tracking, commission, slippage, equity curve |
| **12 Strategies** | See Mathematical Models below |
| **Ensemble Voting** | Weighted consensus from all strategies with min-confidence threshold |
| **Auto-Trader** | Configurable max positions, position size %, stop-loss %, take-profit %, cooldown |
| **Backtesting** | Historical, Monte Carlo (N scenarios), Walk-Forward Optimization |
| **Analytics** | Sharpe, Sortino, Calmar, Win Rate, Profit Factor, CAGR, Max Drawdown, VaR, Expectancy |
| **Risk Management** | Kelly Criterion sizing, drawdown limits, per-position risk limits |
| **Web Dashboard** | Three-column layout (sidebar / main / trade log), live Chart.js charts |
| **Persistence** | SQLite database — portfolio, positions, orders, trades, equity history survive restarts |

---

## Mathematical Models

### 1. Moving Average Crossover

**Formula:**
```
SMA(n) = (1/n) · Σᵢ₌₁ⁿ price[t-i+1]

Signal:
  BUY  if SMA(fast) crosses ABOVE SMA(slow)  [Golden Cross]
  SELL if SMA(fast) crosses BELOW SMA(slow)  [Death Cross]
```

Two variants: `10/30` and `20/50` period combinations.

### 2. RSI (Relative Strength Index)

**Formula:**
```
RSI = 100 - 100 / (1 + RS)

RS = AvgGain(n) / AvgLoss(n)

AvgGain(n) = (α · AvgGainₜ₋₁ + gainₜ) / n      [α = n-1]
AvgLoss(n) = (α · AvgLossₜ₋₁ + lossₜ) / n

Signal:
  BUY  if RSI ≤ 30 (oversold) and rising
  SELL if RSI ≥ 70 (overbought) and falling
```

Two variants: `14-period (30/70)` and `7-period (25/75)`.

### 3. MACD (Moving Average Convergence Divergence)

**Formula:**
```
MACD Line = EMA(fast) − EMA(slow)      [12, 26]
Signal Line = EMA(MACD, signal)        [9]
Histogram = MACD Line − Signal Line

Signal:
  BUY  if Histogram crosses from negative to positive
  SELL if Histogram crosses from positive to negative
```

### 4. Bollinger Bands

**Formula:**
```
Middle Band = SMA(20)
Upper Band  = SMA(20) + k · σ        [k = 2]
Lower Band  = SMA(20) - k · σ

where σ = √[ (1/n) · Σ(price - SMA)² ]

Signal:
  BUY  if price touches or breaks below Lower Band
  SELL if price touches or breaks above Upper Band
```

### 5. VWAP (Volume-Weighted Average Price)

**Formula:**
```
VWAP = Σ(Price · Volume) / Σ(Volume)

Signal:
  BUY  if price < VWAP - threshold     [undervalued]
  SELL if price > VWAP + threshold     [overvalued]
```

### 6. Momentum Strategy

**Formula:**
```
Return = (price[t] - price[t-n]) / price[t-n]

LR Slope = linear regression slope of last n closes

Signal:
  BUY  if Return > threshold AND Slope > 0
  SELL if Return < -threshold AND Slope < 0
```

Two variants: `10-period (3%)` and `20-period (5%)`.

### 7. ADX (Average Directional Index)

**Formula:**
```
TR = max(H-L, |H-Cₚᵣₑᵥ|, |L-Cₚᵣₑᵥ|)
+DM = max(H - Hₚᵣₑᵥ, 0)   if H - Hₚᵣₑᵥ > Lₚᵣₑᵥ - L
-DM = max(Lₚᵣₑᵥ - L, 0)   if Lₚᵣₑᵥ - L > H - Hₚᵣₑᵥ

ATR = SMA(TR, 14)
+DI = 100 · SMA(+DM, 14) / ATR
-DI = 100 · SMA(-DM, 14) / ATR
DX  = 100 · |+DI - DI| / (+DI + -DI)
ADX = SMA(DX, 14)

Signal:
  BUY if ADX > 25  [strong trend]
```

### 8. Ichimoku Cloud

**Components:**
```
Tenkan-sen (Conversion) = (HH(9) + LL(9)) / 2
Kijun-sen (Base)        = (HH(26) + LL(26)) / 2
Senkou A (Span A)       = (Tenkan + Kijun) / 2
Senkou B (Span B)       = (HH(52) + LL(52)) / 2

Signal:
  BUY  if Tenkan > Kijun AND price > Kijun  [bullish TK cross]
  SELL if Tenkan < Kijun AND price < Kijun  [bearish TK cross]
```

### 9. Trend Following (Golden Cross / Death Cross)

**Formula:**
```
SMA(50) and SMA(200)

BUY  (Golden Cross)  → SMA(50) crosses ABOVE SMA(200)
SELL (Death Cross)   → SMA(50) crosses BELOW SMA(200)

Stop Loss: recent swing low (buy) / swing high (sell)
Target: 2 × stop distance (2:1 R:R)
```

### Ensemble Consensus

```
For each symbol:
  Evaluate all 12 strategies

  buy_conf   = avg(confidence of BUY signals)
  sell_conf  = avg(confidence of SELL signals)
  buy_adj    = count(BUY) / 12
  sell_adj   = count(SELL) / 12

  buy_score  = buy_conf  × (0.5 + 0.5 × buy_adj)
  sell_score = sell_conf × (0.5 + 0.5 × sell_adj)

  Action:
    BUY  if buy_score  > threshold AND buy_score  > sell_score
    SELL if sell_score > threshold AND sell_score > buy_score
    HOLD otherwise
```

### Performance Analytics

| Metric | Formula | Interpretation |
|--------|---------|----------------|
| **Sharpe Ratio** | `(R̅ − Rf) / σ(R)` | Risk-adjusted return (>1 good, >2 great) |
| **Sortino Ratio** | `(R̅ − Rf) / σ₋(R)` | Downside risk-adjusted return |
| **Calmar Ratio** | `CAGR / MaxDD` | Return relative to peak-to-trough drawdown |
| **Win Rate** | `Wins / (Wins + Losses)` | Percentage of profitable trades |
| **Profit Factor** | `Gross Profit / Gross Loss` | (>1.5 good, >2 excellent) |
| **CAGR** | `(Eq_end/Eq₀)^(1/years) − 1` | Compound Annual Growth Rate |
| **Max Drawdown** | `min(Eq_peak − Eq_trough) / Eq_peak` | Worst peak-to-trough loss |
| **VaR (95%)** | `percentile(returns, 5)` | 95% confidence minimum return |
| **Kelly Criterion** | `f* = (p·b - q) / b` | Optimal fraction to bet |

---

## Installation

```bash
# Clone the repository
git clone https://github.com/PyAryan21/PaperTRADER.git
cd PaperTRADER

# Create virtual environment (recommended)
python -m venv .venv
.venv\Scripts\activate     # Windows
source .venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Run the platform
python run.py
```

Open **http://127.0.0.1:8765** in your browser.

---

## Usage

### Web Dashboard

| Panel | Description |
|-------|-------------|
| **Sidebar** | Account equity/cash/P&L, performance metrics (Sharpe, Sortino, Win Rate), auto-trader controls |
| **Equity Chart** | Live equity curve with adjustable timespan |
| **Price Chart** | Price chart for any symbol with SMA/EMA/Bollinger overlay |
| **Positions** | Open positions with entry price, market value, unrealized P&L |
| **Orders** | Open orders with cancel action |
| **Order Form** | Place manual orders: Market, Limit, Stop, Stop-Limit, Trailing Stop, OCO, Bracket |
| **Recent Trades** | Last 30 trade executions |
| **Market Table** | All 25 stocks with price, change, bid/ask, and live strategy signal |
| **Trade Log** | Real-time scrolling log of all trade activity |
| **Backtest** | Run backtest or Monte Carlo simulation on any symbol |
| **Reset** | Reset portfolio to initial state |

### Auto-Trader Configuration

| Parameter | Default | Description |
|-----------|---------|-------------|
| Max Positions | 4 | Maximum concurrent positions |
| Position Size | 8% | Percent of equity per position |
| Min Confidence | 0.25 | Minimum consensus score to act |
| Stop Loss | 7% | Automatic stop-loss below entry |
| Take Profit | 14% | Automatic take-profit above entry |

### API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Web dashboard |
| GET | `/api/portfolio` | Portfolio summary (equity, cash, positions) |
| GET | `/api/market` | All market data |
| GET | `/api/market/{symbol}` | Single symbol data |
| GET | `/api/history/{symbol}` | Price history |
| GET | `/api/orderbook/{symbol}` | Order book (bids/asks) |
| GET | `/api/orders` | All orders |
| GET | `/api/orders/open` | Open orders only |
| POST | `/api/orders` | Create order |
| POST | `/api/orders/{id}/cancel` | Cancel order |
| GET | `/api/trades` | Recent trades |
| GET | `/api/analytics` | Performance analytics report |
| GET | `/api/strategy/signals/{symbol}` | Strategy signals for symbol |
| GET | `/api/strategy/all-signals` | Consensus signals for all symbols |
| GET | `/api/strategies` | Strategy list and performance |
| GET/POST | `/api/auto-trade` | Get/set auto-trader config |
| POST | `/api/reset` | Reset portfolio to $100,000 |
| GET | `/api/backtest/{symbol}` | Run backtest |
| GET | `/api/backtest/monte-carlo/{symbol}` | Run Monte Carlo simulation |
| WS | `/ws` | WebSocket live feed |

---

## Configuration

Edit `paper_trader/config.py`:

```python
class Config:
    INITIAL_CASH: float = 100000.0     # Starting capital
    COMMISSION_RATE: float = 0.001     # 0.1% per trade
    SLIPPAGE: float = 0.001            # 0.1% slippage
    TICK_INTERVAL_SECONDS: float = 1.0 # Base tick interval
    SPEED_MULTIPLIER: float = 60.0     # 60x real-time speed
    API_HOST: str = "127.0.0.1"        # Bind address
    API_PORT: int = 8765               # Web port
```

---

## Project Structure

```
paper_trader/
├── __init__.py
├── main.py           # FastAPI app, WebSocket, auto-trader loop, API routes
├── config.py         # Configuration constants
├── market.py         # Market data engine (GBM price simulation)
├── portfolio.py      # Portfolio manager (positions, P&L, margin)
├── orders.py         # Order manager (all order types, fill engine)
├── strategies.py     # 12 strategy implementations + consensus engine
├── indicators.py     # Technical indicators (SMA, EMA, RSI, MACD, etc.)
├── analytics.py      # Performance analytics (Sharpe, Sortino, Calmar)
├── backtest.py       # Backtest engine (historical, Monte Carlo, walk-forward)
├── risk.py           # Risk manager (Kelly, drawdown, position sizing)
├── database.py       # SQLite persistence layer
├── requirements.txt  # Python dependencies
├── run.py            # Entry point
├── static/
│   ├── style.css     # Pure black CSS theme with neon accents
│   └── app.js        # Frontend logic (Chart.js, WebSocket, UI controls)
└── templates/
    └── index.html    # Single-page web dashboard
```

---

## Tech Stack

| Component | Technology |
|-----------|------------|
| Backend | Python 3.10+, FastAPI, Uvicorn |
| Frontend | Vanilla JS, Chart.js 4.4 |
| WebSocket | FastAPI WebSocket |
| Database | SQLite (via aiosqlite + SQLAlchemy async) |
| Calculations | NumPy |
| Styling | Pure CSS (no frameworks) |
| Simulation | Geometric Brownian Motion with volatility clustering |

---

## License

MIT License — see [LICENSE](LICENSE).

---

*Built with Python, FastAPI, and a lot of math.*
