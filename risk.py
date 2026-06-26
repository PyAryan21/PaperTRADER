from dataclasses import dataclass
from typing import List, Optional
import math
from .config import Config


@dataclass
class RiskLimits:
    max_position_size_pct: float = 0.25
    max_single_position_pct: float = 0.10
    max_leverage: float = 2.0
    max_daily_loss_pct: float = 0.05
    max_drawdown_pct: float = 0.25
    min_cash_buffer_pct: float = 0.05
    max_correlation_exposure: float = 0.40
    max_sector_exposure: float = 0.30


class RiskManager:
    def __init__(self, limits: Optional[RiskLimits] = None):
        self.limits = limits or RiskLimits()
        self.daily_pnl = 0.0
        self.peak_equity = 0.0
        self.daily_trades = 0

    def check_order(self, portfolio_value: float, cash: float, symbol: str,
                    side: str, quantity: float, price: float,
                    current_positions: dict) -> tuple[bool, str]:
        order_value = quantity * price

        if side == "BUY":
            cost = order_value * (1 + Config.COMMISSION_RATE)
            if cost > cash:
                return False, f"Insufficient cash: need ${cost:.2f}, have ${cash:.2f}"

            max_single = portfolio_value * self.limits.max_single_position_pct
            existing = current_positions.get(symbol, 0)
            new_exposure = (existing + quantity) * price
            if new_exposure > max_single:
                return False, f"Position size ${new_exposure:.2f} exceeds max single ${max_single:.2f}"

            total_exposure = sum(
                abs(qty) * self._get_price(sym)
                for sym, qty in current_positions.items()
            )
            new_total = total_exposure + order_value
            if new_total > portfolio_value * self.limits.max_leverage:
                return False, "Total exposure exceeds max leverage"

        elif side == "SELL":
            existing = current_positions.get(symbol, 0)
            if quantity > existing:
                if self.limits.max_leverage <= 1:
                    return False, f"Cannot sell {quantity} shares, only {existing} held"

        min_cash = portfolio_value * self.limits.min_cash_buffer_pct
        if side == "BUY" and cash - order_value < min_cash:
            return False, f"Cash after trade ${cash - order_value:.2f} below minimum ${min_cash:.2f}"

        return True, "OK"

    def check_daily_loss(self, day_pnl: float, portfolio_value: float) -> tuple[bool, str]:
        if portfolio_value <= 0:
            return False, "Portfolio value is zero or negative"
        daily_loss_pct = abs(day_pnl) / portfolio_value if day_pnl < 0 else 0
        if daily_loss_pct > self.limits.max_daily_loss_pct:
            return False, f"Daily loss {daily_loss_pct:.1%} exceeds limit {self.limits.max_daily_loss_pct:.1%}"
        return True, "OK"

    def check_drawdown(self, current_equity: float) -> tuple[bool, str, float]:
        self.peak_equity = max(self.peak_equity, current_equity)
        if self.peak_equity <= 0:
            return True, "OK", 0.0
        dd = (self.peak_equity - current_equity) / self.peak_equity
        if dd > self.limits.max_drawdown_pct:
            return False, f"Drawdown {dd:.1%} exceeds limit {self.limits.max_drawdown_pct:.1%}", dd
        return True, "OK", dd

    def kelly_criterion(self, win_rate: float, avg_win: float, avg_loss: float) -> float:
        if avg_loss == 0:
            return 0
        b = avg_win / avg_loss
        q = 1 - win_rate
        if b <= 0:
            return 0
        kelly = (b * win_rate - q) / b
        return max(0, min(kelly, 0.25))

    def position_size_kelly(self, portfolio_value: float, win_rate: float,
                            avg_win: float, avg_loss: float,
                            volatility_pct: float = 0.02) -> float:
        kelly_pct = self.kelly_criterion(win_rate, avg_win, avg_loss)
        if kelly_pct <= 0:
            return 0
        vol_adjustment = 0.02 / max(volatility_pct, 0.001)
        adjusted = kelly_pct * vol_adjustment * 0.5
        return portfolio_value * min(adjusted, self.limits.max_single_position_pct)

    def var(self, portfolio_value: float, returns: List[float],
            confidence: float = 0.95, horizon: int = 1) -> float:
        if len(returns) < 30:
            return portfolio_value * 0.02 * math.sqrt(horizon)
        sorted_rets = sorted(returns)
        idx = max(0, int((1 - confidence) * len(sorted_rets)) - 1)
        var_pct = abs(sorted_rets[idx]) * math.sqrt(horizon)
        return portfolio_value * var_pct

    def _get_price(self, symbol: str) -> float:
        return 100.0
