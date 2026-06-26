import asyncio
import json
import random
from datetime import datetime
from typing import Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
import os

from .database import init_db, async_session, Order, Trade as DBTrade, EquityHistory
from .config import Config
from .market import MarketDataEngine
from .portfolio import PortfolioManager
from .orders import OrderManager, OrderType, TimeInForce
from .strategies import StrategyEngine
from .analytics import PerformanceAnalytics
from .backtest import BacktestEngine
from .risk import RiskManager, RiskLimits

market_engine = MarketDataEngine()
portfolio_manager = PortfolioManager(market_engine)
order_manager = OrderManager(portfolio_manager, market_engine)
strategy_engine = StrategyEngine()
backtest_engine = BacktestEngine()
risk_manager = RiskManager()
auto_trader_enabled = True
auto_trader_task = None


class OrderRequest(BaseModel):
    symbol: str
    order_type: str = "MARKET"
    side: str = "BUY"
    quantity: float
    price: Optional[float] = None
    stop_price: Optional[float] = None
    trail_percent: Optional[float] = None
    time_in_force: str = "GTC"
    oco_group: Optional[str] = None
    bracket_tp: Optional[float] = None
    bracket_sl: Optional[float] = None


class AutoTradeConfig(BaseModel):
    enabled: bool
    max_positions: int = 5
    position_size_pct: float = 0.10
    min_confidence: float = 0.30
    stop_loss_pct: float = 0.07
    take_profit_pct: float = 0.14
    rebalance_interval: int = 60


auto_config = AutoTradeConfig(enabled=True, max_positions=4, position_size_pct=0.08, min_confidence=0.25, stop_loss_pct=0.07, take_profit_pct=0.14)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await portfolio_manager.load_from_db()
    market_engine.add_listener(lambda eng: order_manager.process_market(eng))
    market_engine.add_listener(lambda eng: portfolio_manager.update_prices())
    asyncio.create_task(market_engine.run())
    asyncio.create_task(auto_trader_loop())
    yield
    market_engine.stop()


app = FastAPI(title="PaperTrader Pro", lifespan=lifespan)
templates = Jinja2Templates(
    directory=os.path.join(os.path.dirname(__file__), "templates")
)
app.mount(
    "/static",
    StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")),
    name="static",
)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/api/portfolio")
async def get_portfolio():
    portfolio_manager.update_prices()
    summary = portfolio_manager.get_portfolio_summary()
    return summary


@app.get("/api/positions")
async def get_positions():
    portfolio_manager.update_prices()
    return {"positions": portfolio_manager.get_portfolio_summary()["positions"]}


@app.get("/api/market/{symbol}")
async def get_market(symbol: str):
    if symbol not in market_engine.symbols:
        raise HTTPException(404, f"Symbol {symbol} not found")
    s = market_engine.symbols[symbol]
    return {
        "symbol": symbol,
        "price": s["price"],
        "bid": s["bid"],
        "ask": s["ask"],
        "high": s["high"],
        "low": s["low"],
        "volume": s["volume"],
        "change": round(s["price"] - s["prev_close"], 2),
        "change_pct": round((s["price"] - s["prev_close"]) / s["prev_close"] * 100, 2),
        "prev_close": round(s["prev_close"], 2),
        "timestamp": s["last_update"].isoformat(),
    }


@app.get("/api/market")
async def get_all_markets():
    result = []
    for sym, s in market_engine.symbols.items():
        result.append({
            "symbol": sym,
            "price": s["price"],
            "bid": s["bid"],
            "ask": s["ask"],
            "change": round(s["price"] - s["prev_close"], 2),
            "change_pct": round((s["price"] - s["prev_close"]) / s["prev_close"] * 100, 2),
            "high": s["high"],
            "low": s["low"],
            "volume": s["volume"],
        })
    return {"symbols": result}


@app.get("/api/history/{symbol}")
async def get_history(symbol: str, periods: int = 200):
    history = market_engine.get_history(symbol, periods)
    return {
        "symbol": symbol,
        "history": [
            {
                "timestamp": h["timestamp"].isoformat() if hasattr(h["timestamp"], "isoformat") else h["timestamp"],
                "open": h["open"],
                "high": h["high"],
                "low": h["low"],
                "close": h["close"],
                "volume": h.get("volume", 0),
            }
            for h in history
        ]
    }


@app.get("/api/orderbook/{symbol}")
async def get_orderbook(symbol: str):
    if symbol not in market_engine.order_books:
        raise HTTPException(404, "Symbol not found")
    return market_engine.order_books[symbol]


@app.get("/api/orders")
async def get_orders():
    return {"orders": order_manager.get_order_summary()}


@app.get("/api/orders/open")
async def get_open_orders():
    return {"orders": [o.to_dict() for o in order_manager.get_open_orders()]}


@app.post("/api/orders")
async def create_order(req: OrderRequest):
    if req.symbol not in market_engine.symbols:
        raise HTTPException(400, f"Unknown symbol: {req.symbol}")

    if req.side not in ("BUY", "SELL"):
        raise HTTPException(400, "Side must be BUY or SELL")

    try:
        ot = OrderType[req.order_type]
        tif = TimeInForce[req.time_in_force]
    except KeyError:
        raise HTTPException(400, "Invalid order type or time in force")

    if ot == OrderType.MARKET and req.price:
        ot = OrderType.LIMIT

    price = req.price or market_engine.get_price(req.symbol)
    if ot == OrderType.MARKET:
        price = None

    order = order_manager.create_order(
        symbol=req.symbol, order_type=ot, side=req.side,
        quantity=req.quantity, price=price,
        stop_price=req.stop_price, trail_percent=req.trail_percent,
        time_in_force=tif, oco_group=req.oco_group,
        bracket_tp=req.bracket_tp, bracket_sl=req.bracket_sl,
    )
    return {"order": order.to_dict()}


@app.post("/api/orders/{order_id}/cancel")
async def cancel_order(order_id: str):
    success = order_manager.cancel_order(order_id)
    if not success:
        raise HTTPException(400, "Order could not be cancelled")
    return {"status": "cancelled"}


@app.get("/api/trades")
async def get_trades():
    trades = sorted(
        portfolio_manager.trades,
        key=lambda t: t["timestamp"],
        reverse=True
    )[:100]
    return {"trades": trades}


@app.get("/api/analytics")
async def get_analytics():
    portfolio_manager.update_prices()
    equity_curve = [h["equity"] for h in portfolio_manager.equity_history]
    timestamps = []
    try:
        timestamps = [
            datetime.fromisoformat(h["timestamp"]) if isinstance(h["timestamp"], str)
            else h.get("timestamp", datetime.utcnow())
            for h in portfolio_manager.equity_history
        ]
    except Exception:
        timestamps = [datetime.utcnow()] * len(equity_curve)

    if len(equity_curve) < 2:
        equity_curve = [Config.INITIAL_CASH, Config.INITIAL_CASH]
        timestamps = [datetime.utcnow(), datetime.utcnow()]

    report = PerformanceAnalytics.get_full_report(
        portfolio_manager.returns,
        equity_curve,
        portfolio_manager.trades,
        timestamps,
    )
    return report


@app.get("/api/strategy/signals/{symbol}")
async def get_signals(symbol: str):
    history = market_engine.get_history(symbol, 200)
    price = market_engine.get_price(symbol)
    consensus = strategy_engine.get_consensus(symbol, history, price)
    all_signals = strategy_engine.evaluate_all(symbol, history, price)
    return {
        "symbol": symbol,
        "price": price,
        "consensus": {
            "action": consensus.action if consensus else "HOLD",
            "confidence": consensus.confidence if consensus else 0,
            "reason": consensus.reason if consensus else "",
        } if consensus else {"action": "HOLD", "confidence": 0, "reason": "No clear signal"},
        "signals": [
            {
                "strategy": "",
                "action": s.action,
                "confidence": s.confidence,
                "reason": s.reason,
            }
            for s in all_signals
        ]
    }


@app.get("/api/strategies")
async def get_strategies():
    return {"strategies": strategy_engine.get_strategy_performance()}


@app.post("/api/auto-trade")
async def set_auto_trade(config: AutoTradeConfig):
    global auto_trader_enabled, auto_config, auto_trader_task
    auto_config = config
    auto_trader_enabled = config.enabled
    auto_last_trade_time.clear()
    return {"enabled": auto_trader_enabled, "config": config.dict()}


@app.get("/api/auto-trade")
async def get_auto_trade():
    return {"enabled": auto_trader_enabled, "config": auto_config.dict()}


@app.post("/api/reset")
async def reset_portfolio():
    global portfolio_manager, order_manager, risk_manager
    portfolio_manager.__init__(market_engine)
    order_manager = OrderManager(portfolio_manager, market_engine)
    risk_manager = RiskManager()
    market_engine.reset_session()
    return {"status": "reset"}


@app.get("/api/backtest/{symbol}")
async def run_backtest(symbol: str):
    history = market_engine.get_history(symbol, 500)
    if len(history) < 100:
        history = market_engine._generate_history(
            symbol, market_engine.get_price(symbol),
            market_engine.symbols.get(symbol, {}).get("volatility", 0.25),
            500
        )

    def ma_strategy(sym, hist, price):
        closes = [h["close"] for h in hist]
        if len(closes) < 50:
            return None
        fast = sum(closes[-10:]) / 10
        slow = sum(closes[-30:]) / 30
        if fast > slow and len(closes) > 30 and (sum(closes[-11:-1]) / 10) <= (sum(closes[-31:-1]) / 30):
            return "BUY"
        if fast < slow and len(closes) > 30 and (sum(closes[-11:-1]) / 10) >= (sum(closes[-31:-1]) / 30):
            return "SELL"
        return None

    result = backtest_engine.run(symbol, history, ma_strategy)
    return result.to_dict()


@app.get("/api/backtest/monte-carlo/{symbol}")
async def run_monte_carlo(symbol: str):
    history = market_engine.get_history(symbol, 500)
    if len(history) < 100:
        return {"error": "Not enough history"}

    def ma_strategy(sym, hist, price):
        closes = [h["close"] for h in hist]
        if len(closes) < 50:
            return None
        fast = sum(closes[-10:]) / 10
        slow = sum(closes[-30:]) / 30
        if fast > slow and (sum(closes[-11:-1]) / 10) <= (sum(closes[-31:-1]) / 30):
            return "BUY"
        if fast < slow and (sum(closes[-11:-1]) / 10) >= (sum(closes[-31:-1]) / 30):
            return "SELL"
        return None

    mc = backtest_engine.run_monte_carlo(symbol, history, ma_strategy, 50)
    return {"symbol": symbol, "monte_carlo": mc}


@app.get("/api/strategy/all-signals")
async def get_all_signals():
    results = {}
    for sym in Config.DEFAULT_SYMBOLS:
        history = market_engine.get_history(sym, 200)
        price = market_engine.get_price(sym)
        consensus = strategy_engine.get_consensus(sym, history, price)
        results[sym] = {
            "price": price,
            "action": consensus.action if consensus else "HOLD",
            "confidence": consensus.confidence if consensus else 0,
            "reason": consensus.reason if consensus else "",
        }
    return {"signals": results}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    last_equity = 0
    try:
        while True:
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=1.0)
            except asyncio.TimeoutError:
                data = None
            portfolio_manager.update_prices()
            summary = portfolio_manager.get_portfolio_summary()
            eq = summary["equity"]
            trades = sorted(
                portfolio_manager.trades,
                key=lambda t: t["timestamp"],
                reverse=True
            )[:30]
            msg = {
                "type": "update",
                "portfolio": summary,
                "market": {
                    sym: {
                        "price": s["price"],
                        "bid": s["bid"],
                        "ask": s["ask"],
                        "change": round(s["price"] - s["prev_close"], 2),
                        "change_pct": round((s["price"] - s["prev_close"]) / s["prev_close"] * 100, 2),
                        "high": s["high"],
                        "low": s["low"],
                    }
                    for sym, s in market_engine.symbols.items()
                },
                "trades": trades,
                "timestamp": datetime.utcnow().isoformat(),
                "strategy_signals": {},
            }
            signals = {}
            for sym in Config.DEFAULT_SYMBOLS:
                history = market_engine.get_history(sym, 200)
                price = market_engine.get_price(sym)
                sig = strategy_engine.get_consensus(sym, history, price)
                if sig:
                    signals[sym] = {"action": sig.action, "confidence": sig.confidence, "reason": sig.reason}
            msg["strategy_signals"] = signals
            await websocket.send_json(msg)
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        pass
    except Exception:
        pass


auto_last_trade_time: dict = {}

async def auto_trader_loop():
    while True:
        try:
            sleep_secs = 30 * Config.TICK_INTERVAL_SECONDS / Config.SPEED_MULTIPLIER
            await asyncio.sleep(sleep_secs)
            if not auto_trader_enabled:
                continue
            portfolio_manager.update_prices()
            summary = portfolio_manager.get_portfolio_summary()
            current_positions = {p["symbol"]: p["quantity"] for p in summary["positions"]}
            equity = summary["equity"]
            cash = summary["cash"]
            max_pos = auto_config.max_positions
            pos_size_pct = auto_config.position_size_pct
            now = datetime.utcnow()

            all_signals = []
            for sym in Config.DEFAULT_SYMBOLS:
                history = market_engine.get_history(sym, 250)
                price = market_engine.get_price(sym)
                consensus = strategy_engine.get_consensus(sym, history, price)
                if consensus and consensus.confidence >= auto_config.min_confidence:
                    all_signals.append(consensus)

            buy_signals = [s for s in all_signals if s.action == "BUY"]
            sell_signals = [s for s in all_signals if s.action == "SELL"]
            buy_signals.sort(key=lambda s: s.confidence, reverse=True)

            for sig in sell_signals:
                if sig.symbol not in current_positions or current_positions[sig.symbol] <= 0:
                    continue
                last = auto_last_trade_time.get(sig.symbol)
                if last and (now - last).total_seconds() < 300:
                    continue
                qty = current_positions[sig.symbol]
                order_manager.create_order(
                    symbol=sig.symbol, order_type=OrderType.MARKET,
                    side="SELL", quantity=qty,
                )
                auto_last_trade_time[sig.symbol] = now

            open_count = len([s for s in current_positions if current_positions[s] > 0])
            for sig in buy_signals:
                if open_count >= max_pos:
                    break
                if sig.symbol in current_positions and current_positions[sig.symbol] > 0:
                    continue
                last = auto_last_trade_time.get(sig.symbol)
                if last and (now - last).total_seconds() < 300:
                    continue
                price = market_engine.get_price(sig.symbol)
                qty = int(equity * pos_size_pct / price)
                if qty > 0 and qty * price <= cash * 0.95:
                    bracket_sl = round(price * (1 - auto_config.stop_loss_pct), 2) if auto_config.stop_loss_pct else None
                    bracket_tp = round(price * (1 + auto_config.take_profit_pct), 2) if auto_config.take_profit_pct else None
                    order_manager.create_order(
                        symbol=sig.symbol, order_type=OrderType.MARKET,
                        side="BUY", quantity=qty,
                        bracket_sl=bracket_sl, bracket_tp=bracket_tp,
                    )
                    cash -= qty * price
                    open_count += 1
                    auto_last_trade_time[sig.symbol] = now
        except Exception as e:
            print(f"[auto_trader] Error: {e}")


def run():
    import uvicorn
    uvicorn.run(
        "paper_trader.main:app",
        host=Config.API_HOST,
        port=Config.API_PORT,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    run()
