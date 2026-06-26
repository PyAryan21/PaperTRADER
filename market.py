import asyncio
import random
import math
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
from collections import defaultdict
from .config import Config


class MarketDataEngine:
    def __init__(self):
        self.symbols: Dict[str, dict] = {}
        self.price_history: Dict[str, List[dict]] = defaultdict(list)
        self.order_books: Dict[str, dict] = {}
        self.listeners: List[Callable] = []
        self.running = False
        self.tick_count = 0
        self.current_time = datetime.now()
        self._init_symbols()

    def _init_symbols(self):
        base_prices = {
            "AAPL": 218.0, "NVDA": 880.0, "MSFT": 425.0, "GOOGL": 175.0,
            "AMZN": 195.0, "META": 510.0, "TSLA": 245.0, "JPM": 200.0,
            "V": 275.0, "WMT": 170.0, "JNJ": 155.0, "MA": 455.0,
            "PG": 165.0, "UNH": 530.0, "HD": 365.0, "DIS": 115.0,
            "BAC": 39.0, "NFLX": 680.0, "ADBE": 560.0, "CRM": 280.0,
            "AMD": 175.0, "INTC": 45.0, "PYPL": 72.0, "KO": 68.0, "PEP": 180.0,
        }
        volatilities = {
            "AAPL": 0.25, "NVDA": 0.50, "MSFT": 0.22, "GOOGL": 0.28,
            "AMZN": 0.30, "META": 0.35, "TSLA": 0.55, "JPM": 0.25,
            "V": 0.22, "WMT": 0.18, "JNJ": 0.17, "MA": 0.24,
            "PG": 0.16, "UNH": 0.22, "HD": 0.24, "DIS": 0.30,
            "BAC": 0.30, "NFLX": 0.38, "ADBE": 0.30, "CRM": 0.32,
            "AMD": 0.45, "INTC": 0.35, "PYPL": 0.40, "KO": 0.16, "PEP": 0.17,
        }
        for sym in Config.DEFAULT_SYMBOLS:
            bp = base_prices.get(sym, 100.0)
            vol = volatilities.get(sym, 0.25)
            self.symbols[sym] = {
                "price": bp,
                "open": bp,
                "high": bp,
                "low": bp,
                "prev_close": bp * (1 + random.gauss(0, vol / 100)),
                "volume": random.randint(1_000_000, 10_000_000),
                "volatility": vol,
                "drift": random.gauss(0, vol / 500),
                "bid": bp * 0.999,
                "ask": bp * 1.001,
                "last_update": datetime.now(),
            }
            self.order_books[sym] = {
                "bids": self._generate_order_book(bp, "bid"),
                "asks": self._generate_order_book(bp, "ask"),
            }
            history = self._generate_history(sym, bp, vol, periods=200)
            self.price_history[sym] = history

    def _generate_order_book(self, price: float, side: str, levels: int = 15):
        book = []
        for i in range(levels):
            if side == "bid":
                p = price * (1 - (i + 1) * 0.0005 - random.gauss(0, 0.0001))
            else:
                p = price * (1 + (i + 1) * 0.0005 + random.gauss(0, 0.0001))
            size = random.randint(100, 5000) * (1 - i * 0.05)
            book.append({"price": round(p, 2), "size": int(max(size, 10))})
        return book

    def _generate_history(self, symbol: str, price: float, vol: float, periods: int = 200) -> List[dict]:
        history = []
        log_returns = np.random.normal(vol / 100 / np.sqrt(252), vol / np.sqrt(252), periods)
        p = price
        t = datetime.now() - timedelta(days=periods)
        for ret in log_returns:
            p *= math.exp(ret)
            ohlc = {
                "timestamp": t,
                "open": round(p * (1 - abs(ret) * random.random()), 2),
                "high": round(p * (1 + abs(ret) * random.random() * 1.5), 2),
                "low": round(p * (1 - abs(ret) * random.random() * 1.5), 2),
                "close": round(p, 2),
                "volume": random.randint(50000, 5000000),
            }
            history.append(ohlc)
            t += timedelta(days=1)
        return history

    def add_listener(self, callback: Callable):
        self.listeners.append(callback)

    def get_price(self, symbol: str) -> float:
        return self.symbols.get(symbol, {}).get("price", 100.0)

    def get_bid_ask(self, symbol: str) -> tuple:
        s = self.symbols.get(symbol, {})
        return s.get("bid", 0), s.get("ask", 0)

    def get_history(self, symbol: str, periods: int = 100) -> List[dict]:
        return self.price_history.get(symbol, [])[-periods:]

    def get_order_book(self, symbol: str) -> dict:
        return self.order_books.get(symbol, {"bids": [], "asks": []})

    def _tick(self):
        self.tick_count += 1
        self.current_time += timedelta(seconds=1)
        for sym, data in self.symbols.items():
            vol = data["volatility"]
            dt = 1 / (252 * 6.5 * 3600)
            ret = data["drift"] * dt + random.gauss(0, 1) * vol * math.sqrt(dt)
            ret = max(min(ret, 0.05), -0.05)
            prev = data["price"]
            new_price = prev * (1 + ret)
            new_price = max(new_price, 0.01)
            spread = new_price * random.uniform(0.0005, 0.003)
            data["price"] = round(new_price, 2)
            data["high"] = max(data["high"], new_price)
            data["low"] = min(data["low"], new_price)
            data["bid"] = round(new_price - spread / 2, 2)
            data["ask"] = round(new_price + spread / 2, 2)
            data["volume"] += random.randint(100, 10000)
            data["last_update"] = self.current_time
            if self.tick_count % random.randint(5, 20) == 0:
                data["drift"] += random.gauss(0, vol / 10000)
                data["drift"] = max(min(data["drift"], vol / 100), -vol / 100)
            if self.tick_count % random.randint(3, 8) == 0:
                self.order_books[sym] = {
                    "bids": self._generate_order_book(new_price, "bid"),
                    "asks": self._generate_order_book(new_price, "ask"),
                }
            self.price_history[sym].append({
                "timestamp": self.current_time,
                "open": prev,
                "high": new_price,
                "low": min(prev, new_price),
                "close": new_price,
                "volume": random.randint(100, 50000),
            })
            if len(self.price_history[sym]) > 5000:
                self.price_history[sym] = self.price_history[sym][-5000:]
        for listener in self.listeners:
            listener(self)

    async def run(self):
        self.running = True
        interval = Config.TICK_INTERVAL_SECONDS / (Config.SPEED_MULTIPLIER / 60)
        while self.running:
            self._tick()
            await asyncio.sleep(interval / Config.SPEED_MULTIPLIER)

    def stop(self):
        self.running = False

    def reset_session(self):
        now = datetime.now()
        for sym, data in self.symbols.items():
            data["high"] = data["price"]
            data["low"] = data["price"]
            data["open"] = data["price"]
            data["prev_close"] = data["price"] * (1 + random.gauss(0, 0.005))
            data["volume"] = random.randint(1_000_000, 10_000_000)
            data["drift"] = random.gauss(0, data["volatility"] / 500)
        self.price_history.clear()
        for sym in self.symbols:
            self.price_history[sym] = self._generate_history(
                sym, self.symbols[sym]["price"], self.symbols[sym]["volatility"], 200
            )
        self.tick_count = 0
