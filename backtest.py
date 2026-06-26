from datetime import datetime, timedelta
from typing import List, Dict, Optional, Callable
import copy
import random
import numpy as np
from collections import defaultdict
from .indicators import sma, ema, rsi, macd, bollinger_bands
from .config import Config


class BacktestResult:
    def __init__(self):
        self.initial_capital: float = Config.INITIAL_CASH
        self.final_equity: float = Config.INITIAL_CASH
        self.total_return: float = 0.0
        self.total_return_pct: float = 0.0
        self.sharpe: float = 0.0
        self.max_drawdown: float = 0.0
        self.win_rate: float = 0.0
        self.profit_factor: float = 0.0
        self.total_trades: int = 0
        self.equity_curve: List[float] = []
        self.trades: List[dict] = []
        self.drawdown_curve: List[float] = []
        self.returns: List[float] = []
        self.metrics: dict = {}

    def to_dict(self) -> dict:
        return {
            "initial_capital": self.initial_capital,
            "final_equity": round(self.final_equity, 2),
            "total_return": round(self.total_return, 2),
            "total_return_pct": round(self.total_return_pct, 2),
            "sharpe": self.sharpe,
            "max_drawdown": round(self.max_drawdown, 2),
            "win_rate": round(self.win_rate, 2),
            "profit_factor": round(self.profit_factor, 2),
            "total_trades": self.total_trades,
            "equity_curve": [round(e, 2) for e in self.equity_curve[-500:]],
            "trades": self.trades[-100:],
            "metrics": self.metrics,
        }


class BacktestEngine:
    def __init__(self):
        self.results: Dict[str, BacktestResult] = {}

    def run(self, symbol: str, history: List[dict], strategy_fn: Callable,
            initial_capital: float = Config.INITIAL_CASH,
            commission_rate: float = Config.COMMISSION_RATE) -> BacktestResult:
        result = BacktestResult()
        result.initial_capital = initial_capital
        cash = initial_capital
        position = 0.0
        avg_entry = 0.0
        trades = []
        equity_curve = [initial_capital]
        returns = []
        peak_equity = initial_capital
        max_dd = 0

        for i in range(50, len(history)):
            bar = history[i]
            price = bar["close"]
            signal = strategy_fn(symbol, history[:i + 1], price)

            if position == 0 and signal == "BUY":
                qty = int(cash * 0.95 / price)
                if qty > 0:
                    cost = qty * price * (1 + commission_rate)
                    if cost <= cash:
                        cash -= cost
                        position = qty
                        avg_entry = price
                        trades.append({
                            "date": bar["timestamp"].isoformat() if hasattr(bar["timestamp"], "isoformat") else str(bar["timestamp"]),
                            "side": "BUY", "quantity": qty, "price": price,
                            "pnl": 0,
                        })

            elif position > 0 and signal == "SELL":
                proceeds = position * price * (1 - commission_rate)
                trade_pnl = position * (price - avg_entry) - position * price * commission_rate
                cash += proceeds
                trades.append({
                    "date": bar["timestamp"].isoformat() if hasattr(bar["timestamp"], "isoformat") else str(bar["timestamp"]),
                    "side": "SELL", "quantity": position, "price": price,
                    "pnl": round(trade_pnl, 2),
                })
                position = 0
                avg_entry = 0

            equity = cash + position * price
            equity_curve.append(equity)
            if len(equity_curve) > 1:
                daily_ret = (equity - equity_curve[-2]) / equity_curve[-2]
                returns.append(daily_ret)
            peak_equity = max(peak_equity, equity)
            dd = (peak_equity - equity) / peak_equity * 100 if peak_equity > 0 else 0
            max_dd = max(max_dd, dd)

        if position > 0:
            final_price = history[-1]["close"]
            proceeds = position * final_price * (1 - commission_rate)
            trade_pnl = position * (final_price - avg_entry) - position * final_price * commission_rate
            cash += proceeds
            trades.append({
                "date": history[-1]["timestamp"].isoformat() if hasattr(history[-1]["timestamp"], "isoformat") else str(history[-1]["timestamp"]),
                "side": "SELL", "quantity": position, "price": final_price,
                "pnl": round(trade_pnl, 2),
            })

        result.final_equity = cash
        result.total_return = cash - initial_capital
        result.total_return_pct = (cash - initial_capital) / initial_capital * 100
        result.max_drawdown = max_dd
        result.total_trades = len([t for t in trades if t["side"] == "SELL"])
        result.trades = trades
        result.equity_curve = equity_curve
        result.returns = returns

        if len(returns) > 1:
            result.sharpe = round(
                np.mean(returns) / max(np.std(returns, ddof=1), 0.0001) * np.sqrt(252),
                3
            )

        winners = [t for t in trades if t.get("pnl", 0) > 0]
        losers = [t for t in trades if t.get("pnl", 0) < 0]
        result.win_rate = len(winners) / max(len([t for t in trades if t["side"] == "SELL"]), 1) * 100
        gross_profit = sum(t["pnl"] for t in winners)
        gross_loss = abs(sum(t["pnl"] for t in losers))
        result.profit_factor = round(gross_profit / max(gross_loss, 0.0001), 3)

        self.results[symbol] = result
        return result

    def run_monte_carlo(self, symbol: str, history: List[dict],
                        strategy_fn: Callable, simulations: int = 100) -> dict:
        results = []
        for _ in range(simulations):
            sampled = random.choices(history[100:], k=len(history) - 100)
            sampled.sort(key=lambda x: x["timestamp"])
            test_history = history[:100] + sampled
            result = self.run(symbol, test_history, strategy_fn)
            results.append(result.total_return_pct)

        if not results:
            return {"mean": 0, "std": 0, "percentile_5": 0, "percentile_95": 0}
        return {
            "mean": round(np.mean(results), 2),
            "std": round(np.std(results, ddof=1), 2),
            "percentile_5": round(np.percentile(results, 5), 2),
            "percentile_25": round(np.percentile(results, 25), 2),
            "median": round(np.median(results), 2),
            "percentile_75": round(np.percentile(results, 75), 2),
            "percentile_95": round(np.percentile(results, 95), 2),
        }

    def walk_forward(self, symbol: str, history: List[dict],
                     strategy_fn: Callable, window: int = 100,
                     step: int = 20) -> BacktestResult:
        result = BacktestResult()
        result.initial_capital = Config.INITIAL_CASH
        cash = Config.INITIAL_CASH
        position = 0.0
        avg_entry = 0.0
        trades = []
        equity_curve = [cash]
        returns = []
        peak_equity = cash
        max_dd = 0

        for start in range(0, len(history) - window - step, step):
            train = history[start:start + window]
            test = history[start + window:start + window + step]
            if len(test) < 5:
                continue

            best_param = self._optimize_ma(symbol, train, "BUY")
            _ = best_param

            for bar in test:
                price = bar["close"]
                signal = strategy_fn(symbol, train + [bar], price)

                if position == 0 and signal == "BUY":
                    qty = int(cash * 0.95 / price)
                    if qty > 0:
                        cost = qty * price * (1 + Config.COMMISSION_RATE)
                        if cost <= cash:
                            cash -= cost
                            position = qty
                            avg_entry = price

                elif position > 0 and signal == "SELL":
                    proceeds = position * price * (1 - Config.COMMISSION_RATE)
                    trade_pnl = position * (price - avg_entry) - position * price * Config.COMMISSION_RATE
                    cash += proceeds
                    trades.append({
                        "date": bar["timestamp"].isoformat() if hasattr(bar["timestamp"], "isoformat") else str(bar["timestamp"]),
                        "side": "SELL", "quantity": position, "price": price,
                        "pnl": round(trade_pnl, 2),
                    })
                    position = 0

                equity = cash + position * price
                equity_curve.append(equity)
                if len(equity_curve) > 1:
                    r = (equity - equity_curve[-2]) / equity_curve[-2]
                    returns.append(r)
                peak_equity = max(peak_equity, equity)
                dd = (peak_equity - equity) / peak_equity * 100
                max_dd = max(max_dd, dd)

        result.final_equity = cash
        result.total_return = cash - Config.INITIAL_CASH
        result.total_return_pct = (cash - Config.INITIAL_CASH) / Config.INITIAL_CASH * 100
        result.max_drawdown = max_dd
        result.total_trades = len([t for t in trades if t["side"] == "SELL"])
        result.trades = trades
        result.equity_curve = equity_curve
        result.returns = returns
        if len(returns) > 1:
            result.sharpe = round(
                np.mean(returns) / max(np.std(returns, ddof=1), 0.0001) * np.sqrt(252), 3
            )
        winners = [t for t in trades if t.get("pnl", 0) > 0]
        losers = [t for t in trades if t.get("pnl", 0) < 0]
        result.win_rate = len(winners) / max(len([t for t in trades if t["side"] == "SELL"]), 1) * 100
        gp = sum(t["pnl"] for t in winners)
        gl = abs(sum(t["pnl"] for t in losers))
        result.profit_factor = round(gp / max(gl, 0.0001), 3)

        self.results["walk_forward"] = result
        return result

    def _optimize_ma(self, symbol: str, history: List[dict], side: str) -> int:
        best_return = -float('inf')
        best_param = 20
        test_returns = []
        price = history[-1]["close"]
        closes = [h["close"] for h in history]
        for period in [10, 15, 20, 25, 30, 40, 50]:
            ma_vals = sma(closes, period)
            if ma_vals[-1] and ma_vals[-5] and price:
                test_returns.append((period, abs(price - ma_vals[-1])))
        if test_returns:
            best_param = min(test_returns, key=lambda x: x[1])[0]
        return best_param

    def compare_strategies(self, symbol: str, history: List[dict],
                           strategies: Dict[str, Callable]) -> Dict[str, dict]:
        results = {}
        for name, fn in strategies.items():
            result = self.run(symbol, history, fn)
            results[name] = result.to_dict()
        return results
