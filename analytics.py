import math
import numpy as np
from typing import List, Optional
from datetime import datetime, timedelta


class PerformanceAnalytics:
    @staticmethod
    def sharpe_ratio(returns: List[float], risk_free_rate: float = 0.04, periods_per_year: int = 252) -> float:
        if len(returns) < 2:
            return 0.0
        excess = [r - risk_free_rate / periods_per_year for r in returns]
        mean_excess = np.mean(excess)
        std_excess = np.std(excess, ddof=1)
        if std_excess == 0:
            return 0.0
        return round(mean_excess / std_excess * math.sqrt(periods_per_year), 3)

    @staticmethod
    def sortino_ratio(returns: List[float], risk_free_rate: float = 0.04, periods_per_year: int = 252) -> float:
        if len(returns) < 2:
            return 0.0
        excess = [r - risk_free_rate / periods_per_year for r in returns]
        downside = [r for r in excess if r < 0]
        if len(downside) < 1:
            return 0.0
        downside_std = np.std(downside, ddof=1)
        if downside_std == 0:
            return 0.0
        mean_excess = np.mean(excess)
        return round(mean_excess / downside_std * math.sqrt(periods_per_year), 3)

    @staticmethod
    def max_drawdown(equity_curve: List[float]) -> tuple:
        if len(equity_curve) < 2:
            return 0.0, 0, 0
        peak = equity_curve[0]
        peak_idx = 0
        max_dd = 0
        max_dd_peak_idx = 0
        max_dd_trough_idx = 0
        for i, val in enumerate(equity_curve):
            if val > peak:
                peak = val
                peak_idx = i
            dd = (peak - val) / peak if peak > 0 else 0
            if dd > max_dd:
                max_dd = dd
                max_dd_peak_idx = peak_idx
                max_dd_trough_idx = i
        return round(max_dd * 100, 2), max_dd_peak_idx, max_dd_trough_idx

    @staticmethod
    def calmar_ratio(returns: List[float], equity_curve: List[float], periods_per_year: int = 252) -> float:
        if len(returns) < 2:
            return 0.0
        total_return = equity_curve[-1] / equity_curve[0] - 1 if equity_curve[0] > 0 else 0
        years = len(returns) / periods_per_year
        if years <= 0:
            return 0.0
        if total_return <= -1:
            return -999.0
        ann_return = (1 + total_return) ** (1 / years) - 1
        max_dd, _, _ = PerformanceAnalytics.max_drawdown(equity_curve)
        if max_dd == 0:
            return 0.0
        return round(ann_return / (max_dd / 100), 3)

    @staticmethod
    def win_rate(trades: List[dict]) -> float:
        if not trades:
            return 0.0
        wins = sum(1 for t in trades if t.get("pnl", 0) > 0)
        return round(wins / len(trades) * 100, 2)

    @staticmethod
    def profit_factor(trades: List[dict]) -> float:
        gross_profit = sum(t["pnl"] for t in trades if t.get("pnl", 0) > 0)
        gross_loss = abs(sum(t["pnl"] for t in trades if t.get("pnl", 0) < 0))
        if gross_loss == 0:
            return float('inf') if gross_profit > 0 else 0.0
        return round(gross_profit / gross_loss, 3)

    @staticmethod
    def avg_trade(trades: List[dict]) -> float:
        if not trades:
            return 0.0
        return round(np.mean([t.get("pnl", 0) for t in trades]), 2)

    @staticmethod
    def avg_win_loss(trades: List[dict]) -> tuple:
        wins = [t["pnl"] for t in trades if t.get("pnl", 0) > 0]
        losses = [t["pnl"] for t in trades if t.get("pnl", 0) < 0]
        avg_win = np.mean(wins) if wins else 0
        avg_loss = abs(np.mean(losses)) if losses else 0
        return round(avg_win, 2), round(avg_loss, 2)

    @staticmethod
    def expectancy(trades: List[dict]) -> float:
        if not trades:
            return 0.0
        win_rate = max(0.001, PerformanceAnalytics.win_rate(trades) / 100)
        avg_win, avg_loss = PerformanceAnalytics.avg_win_loss(trades)
        return round(win_rate * avg_win - (1 - win_rate) * avg_loss, 2)

    @staticmethod
    def returns_distribution(returns: List[float], bins: int = 10) -> dict:
        if len(returns) < 2:
            return {}
        mean = np.mean(returns)
        std = np.std(returns, ddof=1)
        skew = 0
        kurt = 0
        if std > 0 and len(returns) >= 3:
            skew = float(round(np.mean([(r - mean) ** 3 for r in returns]) / (std ** 3), 3))
            kurt = float(round(np.mean([(r - mean) ** 4 for r in returns]) / (std ** 4) - 3, 3))
        return {
            "mean": round(mean, 6),
            "std": round(std, 6),
            "skewness": skew,
            "kurtosis": kurt,
            "min": round(min(returns), 6),
            "max": round(max(returns), 6),
        }

    @staticmethod
    def var(returns: List[float], confidence: float = 0.95) -> float:
        if len(returns) < 5:
            return 0.0
        sorted_rets = sorted(returns)
        idx = max(0, int((1 - confidence) * len(sorted_rets)) - 1)
        return round(sorted_rets[idx], 6)

    @staticmethod
    def cagr(equity_curve: List[float], periods_per_year: int = 252) -> float:
        if len(equity_curve) < 2 or equity_curve[0] <= 0:
            return 0.0
        total_return = equity_curve[-1] / equity_curve[0] - 1
        years = len(equity_curve) / periods_per_year
        if years <= 0:
            return 0.0
        return round(((1 + total_return) ** (1 / years) - 1) * 100, 2)

    @staticmethod
    def monthly_returns(equity_curve: List[float], timestamps: List[datetime]) -> dict:
        if len(equity_curve) < 2 or len(timestamps) < 2:
            return {}
        monthly = {}
        for i in range(1, len(equity_curve)):
            key = timestamps[i].strftime("%Y-%m")
            daily_ret = (equity_curve[i] - equity_curve[i - 1]) / equity_curve[i - 1]
            monthly[key] = monthly.get(key, 1.0) * (1 + daily_ret)
        for k in monthly:
            monthly[k] = round((monthly[k] - 1) * 100, 2)
        return monthly

    @staticmethod
    def get_full_report(returns: List[float], equity_curve: List[float],
                        trades: List[dict], timestamps: Optional[List[datetime]] = None) -> dict:
        max_dd, dd_start, dd_end = PerformanceAnalytics.max_drawdown(equity_curve)
        avg_win, avg_loss = PerformanceAnalytics.avg_win_loss(trades)
        return {
            "sharpe_ratio": PerformanceAnalytics.sharpe_ratio(returns),
            "sortino_ratio": PerformanceAnalytics.sortino_ratio(returns),
            "max_drawdown_pct": max_dd,
            "calmar_ratio": PerformanceAnalytics.calmar_ratio(returns, equity_curve),
            "win_rate_pct": PerformanceAnalytics.win_rate(trades),
            "profit_factor": PerformanceAnalytics.profit_factor(trades),
            "avg_trade": PerformanceAnalytics.avg_trade(trades),
            "avg_win": avg_win,
            "avg_loss": avg_loss,
            "expectancy": PerformanceAnalytics.expectancy(trades),
            "cagr_pct": PerformanceAnalytics.cagr(equity_curve),
            "total_trades": len(trades),
            "var_95": PerformanceAnalytics.var(returns, 0.95),
            "var_99": PerformanceAnalytics.var(returns, 0.99),
            "distribution": PerformanceAnalytics.returns_distribution(returns),
        }
