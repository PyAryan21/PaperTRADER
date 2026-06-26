# PaperTrader Pro — Cheat Sheet

## Account Terms

| Term | Meaning |
|------|---------|
| **Equity** | Total account value = cash + market value of all positions |
| **Cash** | Uninvested cash in the account |
| **Buying Power** | Total $ available to trade (cash + margin capacity) |
| **P&L** | Profit & Loss — total gain/loss since start |
| **Drawdown** | Peak-to-trough decline from the highest equity reached |
| **Realized P&L** | Profit/lock from closed trades (already sold) |
| **Unrealized P&L** | Paper profit/loss on open positions (not yet sold) |

## Performance Metrics

| Term | Meaning | Good? |
|------|---------|-------|
| **Sharpe Ratio** | Return per unit of risk (volatility). Higher = better risk-adjusted returns | >1 good, >2 great |
| **Sortino Ratio** | Like Sharpe but only penalizes downside volatility | >1 good |
| **Win Rate** | % of trades that were profitable | >50% |
| **Profit Factor** | Gross profit ÷ gross loss. 1.5 means you make $1.50 for every $1 lost | >1.5 |
| **CAGR** | Compound Annual Growth Rate — annualized return | Higher is better |
| **Max DD** | Maximum drawdown % — worst peak-to-trough loss | Lower is better |
| **Expectancy** | Average $ you expect to win/lose per trade (win rate × avg win − loss rate × avg loss) | Positive is good |
| **VaR 95%** | Value at Risk — the worst daily loss expected 95% of the time | Lower magnitude is better |
| **Calmar Ratio** | CAGR ÷ Max Drawdown — return relative to worst loss | >1 good |
| **Skewness** | Symmetry of returns. Negative = more small wins + few big losses | Varies |
| **Kurtosis** | Tail risk. Higher = more extreme outcomes | Lower is safer |

## Order Types

| Type | How It Works |
|------|-------------|
| **Market** | Buys/sells immediately at the current best price. Fastest execution |
| **Limit** | Only executes at your specified price or better. May not fill |
| **Stop** | Becomes a market order when price hits the stop price. Used for stop-losses |
| **Stop-Limit** | Becomes a limit order when price hits the stop price. More precise but may not fill |
| **Trailing Stop** | Stop price follows price as it moves favorably. Locks in profits while limiting downside |

### Time in Force

| TIF | Meaning |
|-----|---------|
| **GTC** | Good 'Til Cancelled — stays open indefinitely |
| **Day** | Cancels at market close |
| **IOC** | Immediate-or-Cancel — fills what it can, cancels the rest |
| **FOK** | Fill-or-Kill — must fill completely or cancels entirely |

## Strategies

### 1. Moving Average Crossover (x2)
**How it works:** When a short-term MA crosses above a long-term MA, it's bullish (buy). When it crosses below, it's bearish (sell).
- **Variants:** 10/30 day and 20/50 day crossovers
- **Best for:** Trending markets. Terrible in choppy/sideways markets

### 2. RSI (Relative Strength Index)
**How it works:** Measures if an asset is overbought (>70) or oversold (<30). Buys when oversold and price starts recovering. Sells when overbought and price starts dropping.
- **Variants:** 14-period (standard) and 7-period (more sensitive)
- **Best for:** Mean-reverting markets

### 3. MACD
**How it works:** Tracks momentum using fast/slow EMAs. Buys when the MACD line crosses above the signal line (and histogram turns positive). Sells on the opposite cross.
- **Best for:** Identifying trend direction and strength

### 4. Bollinger Bands
**How it works:** Plots a middle SMA band with upper/lower bands 2 standard deviations away. Buys when price hits the lower band (oversold). Sells when price hits the upper band (overbought).
- **Best for:** Range-bound markets with mean reversion

### 5. VWAP (Volume-Weighted Average Price)
**How it works:** Average price weighted by volume. Buys when price falls significantly below VWAP (discount). Sells when price rises far above VWAP (premium).
- **Best for:** Intraday trading, mean reversion

### 6. Momentum
**How it works:** Measures price change over a period. Buys when price has strong upward momentum with a positive slope. Sells when momentum reverses sharply.
- **Variants:** 10-day and 20-day lookback
- **Best for:** Strong trending markets

### 7. ADX (Average Directional Index)
**How it works:** Measures trend strength (not direction). ADX > 25 = strong trend. Used to confirm whether to trade at all.
- **Best for:** Filtering — trade only when ADX confirms a trend exists

### 8. Ichimoku Cloud
**How it works:** A complete system using multiple lines. The Tenkan-sen (fast) crossing above the Kijun-sen (slow) with price above both is bullish. Reverse is bearish.
- **Best for:** Multi-timeframe analysis, support/resistance

## Auto-Trader Settings

| Setting | What It Controls |
|---------|-----------------|
| **Max Positions** | Maximum number of open positions at once |
| **Size %** | % of total equity allocated per position |
| **Min Confidence** | Minimum consensus score needed to trade (0-1). Higher = fewer but higher-conviction trades |

The auto-trader runs all 11 strategies on all 25 stocks, uses **consensus voting** to decide BUY/SELL/HOLD, and trades automatically — no input needed.

---

### Quick Tips
- The right-side **Trade Log** shows every trade in real-time
- Use the **Backtest** panel to test the MA Crossover strategy on historical data
- **Monitor Mode:** Just watch. **Auto Mode:** Let it trade. You control the aggression
- Toggle the **Auto Trader** switch in the sidebar to enable autonomous trading
