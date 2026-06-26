import uuid
from datetime import datetime
from typing import Dict, Optional, List, Callable
from dataclasses import dataclass, field
from enum import Enum
from .config import Config


class OrderStatus(Enum):
    OPEN = "OPEN"
    PARTIAL = "PARTIAL"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"

class OrderType(Enum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    STOP = "STOP"
    STOP_LIMIT = "STOP_LIMIT"
    TRAILING_STOP = "TRAILING_STOP"
    OCO = "OCO"
    BRACKET = "BRACKET"

class TimeInForce(Enum):
    DAY = "DAY"
    GTC = "GTC"
    IOC = "IOC"
    FOK = "FOK"

@dataclass
class OrderObject:
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    symbol: str = ""
    order_type: OrderType = OrderType.MARKET
    side: str = "BUY"
    quantity: float = 0
    filled_quantity: float = 0
    price: Optional[float] = None
    stop_price: Optional[float] = None
    trail_percent: Optional[float] = None
    trail_activated: bool = False
    trail_stop_price: Optional[float] = None
    oco_group: Optional[str] = None
    bracket_parent_id: Optional[str] = None
    bracket_take_profit: Optional[float] = None
    bracket_stop_loss: Optional[float] = None
    time_in_force: TimeInForce = TimeInForce.GTC
    status: OrderStatus = OrderStatus.OPEN
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    filled_at: Optional[str] = None
    avg_fill_price: Optional[float] = None
    commission: float = 0
    reason: Optional[str] = None
    parent_id: Optional[str] = None

    def to_dict(self):
        return {
            "id": self.id,
            "symbol": self.symbol,
            "order_type": self.order_type.value,
            "side": self.side,
            "quantity": self.quantity,
            "filled_quantity": self.filled_quantity,
            "price": self.price,
            "stop_price": self.stop_price,
            "trail_percent": self.trail_percent,
            "oco_group": self.oco_group,
            "bracket_parent_id": self.bracket_parent_id,
            "time_in_force": self.time_in_force.value,
            "status": self.status.value,
            "created_at": self.created_at,
            "filled_at": self.filled_at,
            "avg_fill_price": self.avg_fill_price,
            "commission": self.commission,
            "reason": self.reason,
        }


class OrderManager:
    def __init__(self, portfolio_manager, market_engine):
        self.portfolio = portfolio_manager
        self.market = market_engine
        self.orders: Dict[str, OrderObject] = {}
        self.oco_groups: Dict[str, List[str]] = {}
        self.bracket_children: Dict[str, List[str]] = {}
        self.order_history: List[OrderObject] = []
        self.trade_callbacks: List[Callable] = []

    def on_trade(self, callback: Callable):
        self.trade_callbacks.append(callback)

    def _calc_commission(self, quantity: float, price: float) -> float:
        return max(quantity * price * Config.COMMISSION_RATE, Config.MIN_COMMISSION)

    def create_order(self, symbol: str, order_type: OrderType, side: str,
                     quantity: float, price: Optional[float] = None,
                     stop_price: Optional[float] = None,
                     trail_percent: Optional[float] = None,
                     time_in_force: TimeInForce = TimeInForce.GTC,
                     oco_group: Optional[str] = None,
                     bracket_tp: Optional[float] = None,
                     bracket_sl: Optional[float] = None,
                     parent_id: Optional[str] = None) -> OrderObject:
        order = OrderObject(
            symbol=symbol, order_type=order_type, side=side,
            quantity=quantity, price=price, stop_price=stop_price,
            trail_percent=trail_percent, time_in_force=time_in_force,
            oco_group=oco_group,
            bracket_take_profit=bracket_tp,
            bracket_stop_loss=bracket_sl,
            parent_id=parent_id,
        )
        if order_type == OrderType.BRACKET:
            entry = self.create_order(
                symbol=symbol, order_type=OrderType.LIMIT,
                side=side, quantity=quantity, price=price,
                time_in_force=TimeInForce.GTC,
                parent_id=order.id,
            )
            self.orders[entry.id] = entry
            self.bracket_children[order.id] = [entry.id]
        else:
            self.bracket_children[order.id] = []

        if bracket_tp:
            tp_side = "SELL" if side == "BUY" else "BUY"
            tp = self.create_order(
                symbol=symbol, order_type=OrderType.LIMIT,
                side=tp_side, quantity=quantity, price=bracket_tp,
                time_in_force=TimeInForce.GTC,
                parent_id=order.id,
            )
            self.orders[tp.id] = tp
            self.bracket_children[order.id].append(tp.id)
        if bracket_sl:
            sl_side = "SELL" if side == "BUY" else "BUY"
            sl = self.create_order(
                symbol=symbol, order_type=OrderType.STOP,
                side=sl_side, quantity=quantity, stop_price=bracket_sl,
                time_in_force=TimeInForce.GTC,
                parent_id=order.id,
            )
            self.orders[sl.id] = sl
            self.bracket_children[order.id].append(sl.id)

        self.orders[order.id] = order
        self.order_history.append(order)
        return order

    def cancel_order(self, order_id: str) -> bool:
        order = self.orders.get(order_id)
        if not order or order.status in (OrderStatus.FILLED, OrderStatus.CANCELLED):
            return False
        order.status = OrderStatus.CANCELLED
        order.reason = "Cancelled by user"
        if order.oco_group:
            oco = self.oco_groups.get(order.oco_group, [])
            for oid in oco:
                if oid in self.orders and self.orders[oid].status == OrderStatus.OPEN:
                    self.orders[oid].status = OrderStatus.CANCELLED
                    self.orders[oid].reason = "OCO sibling cancelled"
        if order.parent_id and order.parent_id in self.bracket_children:
            for child_id in self.bracket_children[order.parent_id]:
                if child_id in self.orders and self.orders[child_id].status == OrderStatus.OPEN:
                    self.orders[child_id].status = OrderStatus.CANCELLED
                    self.orders[child_id].reason = "Bracket cancelled"
        return True

    def process_market(self, engine):
        for oid, order in list(self.orders.items()):
            if order.status not in (OrderStatus.OPEN, OrderStatus.PARTIAL):
                continue
            if order.time_in_force == TimeInForce.DAY:
                now = datetime.utcnow()
                created = datetime.fromisoformat(order.created_at)
                if (now - created).seconds > 23400:
                    order.status = OrderStatus.EXPIRED
                    order.reason = "Day order expired"
                    continue

            bid, ask = self.market.get_bid_ask(order.symbol)
            mid = self.market.get_price(order.symbol)
            remaining = order.quantity - order.filled_quantity
            if remaining <= 0:
                continue

            fill = False
            fill_price = mid

            if order.order_type == OrderType.MARKET:
                fill = True
                fill_price = ask if order.side == "BUY" else bid
                fill_price *= (1 + Config.SLIPPAGE if order.side == "BUY" else 1 - Config.SLIPPAGE)

            elif order.order_type == OrderType.LIMIT:
                if order.side == "BUY" and ask <= order.price:
                    fill = True
                    fill_price = min(ask, order.price)
                elif order.side == "SELL" and bid >= order.price:
                    fill = True
                    fill_price = max(bid, order.price)

            elif order.order_type == OrderType.STOP:
                if order.side == "BUY" and mid >= order.stop_price:
                    fill = True
                    fill_price = ask * (1 + Config.SLIPPAGE)
                elif order.side == "SELL" and mid <= order.stop_price:
                    fill = True
                    fill_price = bid * (1 - Config.SLIPPAGE)

            elif order.order_type == OrderType.STOP_LIMIT:
                triggered = (
                    (order.side == "BUY" and mid >= order.stop_price) or
                    (order.side == "SELL" and mid <= order.stop_price)
                )
                if triggered:
                    if order.side == "BUY" and ask <= order.price:
                        fill = True
                        fill_price = min(ask, order.price)
                    elif order.side == "SELL" and bid >= order.price:
                        fill = True
                        fill_price = max(bid, order.price)

            elif order.order_type == OrderType.TRAILING_STOP:
                if not order.trail_activated:
                    if order.side == "SELL":
                        if mid >= order.stop_price if order.stop_price else True:
                            order.trail_activated = True
                            order.trail_stop_price = mid * (1 - order.trail_percent / 100)
                    else:
                        if mid <= order.stop_price if order.stop_price else True:
                            order.trail_activated = True
                            order.trail_stop_price = mid * (1 + order.trail_percent / 100)

                if order.trail_activated:
                    if order.side == "SELL":
                        trail_price = mid * (1 - order.trail_percent / 100)
                        order.trail_stop_price = max(order.trail_stop_price or 0, trail_price)
                        if mid <= (order.trail_stop_price or 0):
                            fill = True
                            fill_price = bid * (1 - Config.SLIPPAGE)
                    else:
                        trail_price = mid * (1 + order.trail_percent / 100)
                        order.trail_stop_price = min(order.trail_stop_price or float('inf'), trail_price)
                        if mid >= (order.trail_stop_price or float('inf')):
                            fill = True
                            fill_price = ask * (1 + Config.SLIPPAGE)

            if fill:
                if order.time_in_force in (TimeInForce.IOC, TimeInForce.FOK):
                    fill_qty = remaining
                    if order.time_in_force == TimeInForce.FOK:
                        fill_qty_actual = remaining
                    else:
                        fill_qty_actual = remaining
                else:
                    fill_qty_actual = remaining

                trade = self.portfolio.execute_trade(
                    order.symbol, order.side, fill_qty_actual,
                    round(fill_price, 2)
                )
                if trade is None:
                    if order.parent_id:
                        continue
                    order.status = OrderStatus.REJECTED
                    order.reason = f"Insufficient position or cash for {order.side} {order.symbol}"
                    continue
                order.filled_quantity += fill_qty_actual
                order.avg_fill_price = round(fill_price, 2)
                commission = self._calc_commission(fill_qty_actual, fill_price)
                order.commission += commission
                order.commission = round(order.commission, 2)

                if order.time_in_force == TimeInForce.FOK and fill_qty_actual < remaining:
                    order.status = OrderStatus.CANCELLED
                    order.reason = "FOK order could not be fully filled"
                elif order.filled_quantity >= order.quantity:
                    order.status = OrderStatus.FILLED
                    order.filled_at = datetime.utcnow().isoformat()
                    if order.oco_group:
                        oco = self.oco_groups.get(order.oco_group, [])
                        for oid in oco:
                            if oid in self.orders and self.orders[oid].status == OrderStatus.OPEN:
                                self.orders[oid].status = OrderStatus.CANCELLED
                                self.orders[oid].reason = "OCO filled"
                    if order.parent_id and order.parent_id in self.bracket_children:
                        self._activate_bracket_siblings(order.parent_id, order.id)
                elif order.time_in_force == TimeInForce.IOC:
                    order.status = OrderStatus.FILLED
                else:
                    order.status = OrderStatus.PARTIAL

                for cb in self.trade_callbacks:
                    cb(trade, order)

    def _activate_bracket_siblings(self, bracket_id: str, filled_id: str):
        children = self.bracket_children.get(bracket_id, [])
        for cid in children:
            if cid == filled_id:
                continue
            child = self.orders.get(cid)
            if child and child.status == OrderStatus.OPEN:
                child.status = OrderStatus.CANCELLED
                child.reason = "Sibling filled"

    def get_open_orders(self) -> List[OrderObject]:
        return [
            o for o in self.orders.values()
            if o.status in (OrderStatus.OPEN, OrderStatus.PARTIAL)
        ]

    def get_order_summary(self) -> List[dict]:
        all_orders = sorted(
            self.order_history,
            key=lambda o: o.created_at,
            reverse=True
        )
        return [o.to_dict() for o in all_orders[:100]]
