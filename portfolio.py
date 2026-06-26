from datetime import datetime
from typing import Dict, List, Optional
from collections import defaultdict
import asyncio
from .database import async_session, Portfolio, Position, Trade, EquityHistory, PriceHistory
from .config import Config
import sqlalchemy as sa


class PortfolioManager:
    def __init__(self, market_engine):
        self.market = market_engine
        self.cash = Config.INITIAL_CASH
        self.initial_cash = Config.INITIAL_CASH
        self.positions: Dict[str, dict] = {}
        self.trades: List[dict] = []
        self.total_pnl = 0.0
        self.realized_pnl = 0.0
        self.peak_equity = Config.INITIAL_CASH
        self.equity_history: List[dict] = []
        self.returns: List[float] = []
        self.daily_pnl = 0.0

    async def load_from_db(self):
        async with async_session() as session:
            result = await session.execute(sa.select(Portfolio).where(Portfolio.id == 1))
            p = result.scalar_one_or_none()
            if p:
                self.cash = p.cash
                self.total_pnl = p.total_pnl
                self.realized_pnl = p.realized_pnl
            pos_result = await session.execute(
                sa.select(Position).where(Position.portfolio_id == 1)
            )
            for row in pos_result.scalars():
                self.positions[row.symbol] = {
                    "quantity": row.quantity,
                    "avg_entry_price": row.avg_entry_price,
                    "current_price": row.current_price,
                    "unrealized_pnl": row.unrealized_pnl,
                    "realized_pnl": row.realized_pnl,
                }

    async def save_to_db(self):
        async with async_session() as session:
            result = await session.execute(sa.select(Portfolio).where(Portfolio.id == 1))
            p = result.scalar_one_or_none()
            if p:
                p.cash = self.cash
                p.total_pnl = self.total_pnl
                p.realized_pnl = self.realized_pnl
                p.equity_value = self.get_equity()
                p.last_updated = datetime.utcnow()
            for sym, pos in self.positions.items():
                result = await session.execute(
                    sa.select(Position).where(
                        Position.portfolio_id == 1,
                        Position.symbol == sym
                    )
                )
                db_pos = result.scalar_one_or_none()
                if db_pos:
                    db_pos.quantity = pos["quantity"]
                    db_pos.avg_entry_price = pos["avg_entry_price"]
                    db_pos.current_price = pos["current_price"]
                    db_pos.unrealized_pnl = pos["unrealized_pnl"]
                    db_pos.realized_pnl = pos["realized_pnl"]
                else:
                    session.add(Position(
                        portfolio_id=1, symbol=sym,
                        quantity=pos["quantity"],
                        avg_entry_price=pos["avg_entry_price"],
                        current_price=pos["current_price"],
                        unrealized_pnl=pos["unrealized_pnl"],
                        realized_pnl=pos["realized_pnl"],
                    ))
            await session.commit()

    def get_equity(self) -> float:
        pos_value = sum(
            p["quantity"] * self.market.get_price(sym)
            for sym, p in self.positions.items()
        )
        return self.cash + pos_value

    def get_buying_power(self) -> float:
        eq = self.get_equity()
        loan = max(0, sum(p["quantity"] * self.market.get_price(sym)
                          for sym, p in self.positions.items() if p["quantity"] < 0))
        return self.cash + eq * Config.MARGIN_REQUIREMENT

    def update_prices(self):
        now = datetime.utcnow()
        for sym in list(self.positions.keys()):
            price = self.market.get_price(sym)
            pos = self.positions[sym]
            pos["current_price"] = price
            pos["unrealized_pnl"] = pos["quantity"] * (price - pos["avg_entry_price"])
            if pos["quantity"] == 0:
                del self.positions[sym]
        eq = self.get_equity()
        self.peak_equity = max(self.peak_equity, eq)
        dd = (self.peak_equity - eq) / self.peak_equity if self.peak_equity > 0 else 0
        self.equity_history.append({
            "timestamp": now,
            "equity": round(eq, 2),
            "cash": round(self.cash, 2),
            "drawdown": round(dd * 100, 2),
        })
        if len(self.equity_history) > 10000:
            self.equity_history = self.equity_history[-10000:]

    async def apply_interest(self):
        now = datetime.utcnow()
        cash_interest = self.cash * Config.BASE_INTEREST_RATE / (365 * 24 * 3600)
        self.cash += cash_interest
        margin_used = max(0, sum(
            p["quantity"] * self.market.get_price(sym)
            for sym, p in self.positions.items() if p["quantity"] < 0
        ))
        if margin_used > 0:
            margin_cost = margin_used * Config.MARGIN_RATE / (365 * 24 * 3600)
            self.cash -= margin_cost

    def execute_trade(self, symbol: str, side: str, quantity: float, price: float) -> Optional[dict]:
        if side not in ("BUY", "SELL") or quantity <= 0 or price <= 0:
            return None
        commission = max(
            quantity * price * Config.COMMISSION_RATE,
            Config.MIN_COMMISSION
        )
        trade_pnl = 0
        if side == "BUY":
            cost = quantity * price + commission
            if self.cash < cost:
                return None
            self.cash -= cost
            if symbol in self.positions:
                pos = self.positions[symbol]
                total_qty = pos["quantity"] + quantity
                total_cost = pos["avg_entry_price"] * pos["quantity"] + price * quantity
                pos["avg_entry_price"] = total_cost / total_qty if total_qty > 0 else 0
                pos["quantity"] = total_qty
            else:
                self.positions[symbol] = {
                    "quantity": quantity,
                    "avg_entry_price": price,
                    "current_price": price,
                    "unrealized_pnl": 0,
                    "realized_pnl": 0,
                }
        elif side == "SELL":
            if symbol not in self.positions or self.positions[symbol]["quantity"] <= 0:
                return None
            pos = self.positions[symbol]
            qty_sold = min(quantity, pos["quantity"])
            cost_basis = qty_sold * pos["avg_entry_price"]
            proceeds = qty_sold * price - commission
            trade_pnl = proceeds - cost_basis
            self.cash += proceeds
            pos["quantity"] -= qty_sold
            pos["realized_pnl"] += trade_pnl
            self.realized_pnl += trade_pnl
            if pos["quantity"] <= 0:
                del self.positions[symbol]

        trade = {
            "symbol": symbol, "side": side, "quantity": quantity,
            "price": price, "commission": round(commission, 2),
            "pnl": round(trade_pnl, 2),
            "timestamp": datetime.utcnow().isoformat(),
        }
        self.trades.append(trade)
        self.daily_pnl += trade_pnl
        self.total_pnl += trade_pnl
        self.returns.append(trade_pnl / self.get_equity() if self.get_equity() > 0 else 0)
        if len(self.returns) > 1000:
            self.returns = self.returns[-1000:]
        return trade

    def get_portfolio_summary(self) -> dict:
        eq = self.get_equity()
        dd = 0
        if self.peak_equity > 0:
            dd = (self.peak_equity - eq) / self.peak_equity * 100
        pos_details = []
        for sym, p in sorted(self.positions.items()):
            price = self.market.get_price(sym)
            pos_details.append({
                "symbol": sym,
                "quantity": p["quantity"],
                "avg_entry": round(p["avg_entry_price"], 2),
                "current_price": round(price, 2),
                "market_value": round(p["quantity"] * price, 2),
                "unrealized_pnl": round(p["unrealized_pnl"], 2),
                "unrealized_pnl_pct": round(
                    p["unrealized_pnl"] / (p["avg_entry_price"] * p["quantity"]) * 100
                    if p["avg_entry_price"] * p["quantity"] != 0 else 0, 2
                ),
                "realized_pnl": round(p["realized_pnl"], 2),
            })
        return {
            "cash": round(self.cash, 2),
            "equity": round(eq, 2),
            "initial_capital": self.initial_cash,
            "total_pnl": round(eq - self.initial_cash, 2),
            "total_pnl_pct": round((eq - self.initial_cash) / self.initial_cash * 100, 2),
            "realized_pnl": round(self.realized_pnl, 2),
            "unrealized_pnl": round(eq - self.cash - (self.initial_cash - self.cash), 2),
            "buying_power": round(self.get_buying_power(), 2),
            "peak_equity": round(self.peak_equity, 2),
            "drawdown": round(dd, 2),
            "position_count": len(pos_details),
            "total_trades": len(self.trades),
            "positions": pos_details,
            "daily_pnl": round(self.daily_pnl, 2),
            "recent_trades": sorted(
                self.trades[-20:],
                key=lambda t: t["timestamp"],
                reverse=True
            ),
        }
