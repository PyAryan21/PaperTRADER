import math
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
from .indicators import (
    sma, ema, rsi, macd, bollinger_bands, atr, vwap, stochastic,
    obv, adx, ichimoku, linear_regression_slope
)


@dataclass
class Signal:
    symbol: str
    action: str
    confidence: float = 0.5
    quantity: Optional[float] = None
    price: Optional[float] = None
    reason: str = ""


class Strategy(ABC):
    def __init__(self, name: str):
        self.name = name
        self.signals: List[Signal] = []

    @abstractmethod
    def evaluate(self, symbol: str, history: List[dict], price: float) -> Optional[Signal]:
        pass

    def reset(self):
        self.signals.clear()


class MovingAverageCrossover(Strategy):
    def __init__(self, fast_period: int = 10, slow_period: int = 30):
        super().__init__(f"MA_Crossover_{fast_period}_{slow_period}")
        self.fast_period = fast_period
        self.slow_period = slow_period

    def evaluate(self, symbol: str, history: List[dict], price: float) -> Optional[Signal]:
        closes = [h["close"] for h in history]
        if len(closes) < self.slow_period + 2:
            return None
        fast = sma(closes, self.fast_period)
        slow = sma(closes, self.slow_period)
        if fast[-1] is None or slow[-1] is None or fast[-2] is None or slow[-2] is None:
            return None
        if fast[-2] <= slow[-2] and fast[-1] > slow[-1]:
            return Signal(symbol, "BUY", confidence=0.65, reason=f"MA crossover bullish")
        if fast[-2] >= slow[-2] and fast[-1] < slow[-1]:
            return Signal(symbol, "SELL", confidence=0.65, reason=f"MA crossover bearish")
        return None


class RSIStrategy(Strategy):
    def __init__(self, period: int = 14, oversold: int = 30, overbought: int = 70):
        super().__init__(f"RSI_{period}_{oversold}_{overbought}")
        self.period = period
        self.oversold = oversold
        self.overbought = overbought

    def evaluate(self, symbol: str, history: List[dict], price: float) -> Optional[Signal]:
        closes = [h["close"] for h in history]
        vals = rsi(closes, self.period)
        if len(vals) < 3:
            return None
        last, prev = vals[-1], vals[-2]
        if last is None or prev is None:
            return None
        if last <= self.oversold and prev > last:
            return Signal(symbol, "BUY", confidence=0.55, reason=f"RSI oversold {last:.1f}")
        if last >= self.overbought and prev < last:
            return Signal(symbol, "SELL", confidence=0.55, reason=f"RSI overbought {last:.1f}")
        return None


class MACDStrategy(Strategy):
    def __init__(self, fast: int = 12, slow: int = 26, signal: int = 9):
        super().__init__(f"MACD_{fast}_{slow}_{signal}")
        self.fast = fast
        self.slow = slow
        self.signal = signal

    def evaluate(self, symbol: str, history: List[dict], price: float) -> Optional[Signal]:
        closes = [h["close"] for h in history]
        macd_line, signal_line, hist = macd(closes, self.fast, self.slow, self.signal)
        if len(hist) < 3:
            return None
        if hist[-1] is None or hist[-2] is None or hist[-3] is None:
            return None
        if hist[-3] < hist[-2] < hist[-1] and hist[-2] < 0 < hist[-1]:
            return Signal(symbol, "BUY", confidence=0.60, reason="MACD bullish crossover")
        if hist[-3] > hist[-2] > hist[-1] and hist[-2] > 0 > hist[-1]:
            return Signal(symbol, "SELL", confidence=0.60, reason="MACD bearish crossover")
        return None


class BollingerBandsStrategy(Strategy):
    def __init__(self, period: int = 20, num_std: float = 2):
        super().__init__(f"Bollinger_{period}_{num_std}")
        self.period = period
        self.num_std = num_std

    def evaluate(self, symbol: str, history: List[dict], price: float) -> Optional[Signal]:
        closes = [h["close"] for h in history]
        bands = bollinger_bands(closes, self.period, self.num_std)
        if not bands or bands[-1][0] is None:
            return None
        lower, middle, upper = bands[-1]
        prev_close = closes[-2] if len(closes) > 1 else price
        if price <= lower:
            return Signal(symbol, "BUY", confidence=0.50, reason=f"Price at lower BB {lower:.2f}")
        if price >= upper:
            return Signal(symbol, "SELL", confidence=0.50, reason=f"Price at upper BB {upper:.2f}")
        return None


class VWAPStrategy(Strategy):
    def __init__(self, threshold: float = 0.01):
        super().__init__(f"VWAP_{threshold}")
        self.threshold = threshold

    def evaluate(self, symbol: str, history: List[dict], price: float) -> Optional[Signal]:
        highs = [h["high"] for h in history]
        lows = [h["low"] for h in history]
        closes = [h["close"] for h in history]
        volumes = [h.get("volume", 1000000) for h in history]
        vwap_vals = vwap(highs, lows, closes, volumes)
        if not vwap_vals:
            return None
        current_vwap = vwap_vals[-1]
        diff = (price - current_vwap) / current_vwap
        if diff < -self.threshold:
            return Signal(symbol, "BUY", confidence=0.45, reason=f"Price {diff:.2%} below VWAP")
        if diff > self.threshold:
            return Signal(symbol, "SELL", confidence=0.45, reason=f"Price {diff:.2%} above VWAP")
        return None


class MomentumStrategy(Strategy):
    def __init__(self, lookback: int = 20, threshold: float = 0.05):
        super().__init__(f"Momentum_{lookback}_{threshold}")
        self.lookback = lookback
        self.threshold = threshold

    def evaluate(self, symbol: str, history: List[dict], price: float) -> Optional[Signal]:
        closes = [h["close"] for h in history]
        if len(closes) < self.lookback + 1:
            return None
        past_price = closes[-self.lookback]
        returns = (price - past_price) / past_price
        slope = linear_regression_slope(closes, self.lookback)
        if not slope or slope[-1] is None:
            return None
        if returns > self.threshold and slope[-1] > 0:
            return Signal(symbol, "BUY", confidence=0.50, reason=f"Momentum {returns:.2%}")
        if returns < -self.threshold and slope[-1] < 0:
            return Signal(symbol, "SELL", confidence=0.50, reason=f"Reverse momentum {returns:.2%}")
        return None


class ADXStrategy(Strategy):
    def __init__(self, period: int = 14, threshold: float = 25):
        super().__init__(f"ADX_{period}_{threshold}")
        self.period = period
        self.threshold = threshold

    def evaluate(self, symbol: str, history: List[dict], price: float) -> Optional[Signal]:
        highs = [h["high"] for h in history]
        lows = [h["low"] for h in history]
        closes = [h["close"] for h in history]
        adx_vals = adx(highs, lows, closes, self.period)
        if not adx_vals or len(adx_vals) < 3 or adx_vals[-1] is None:
            return None
        if adx_vals[-1] > self.threshold:
            return Signal(symbol, "BUY", confidence=0.35, reason=f"ADX trending {adx_vals[-1]:.1f}")
        return None


class IchimokuStrategy(Strategy):
    def __init__(self):
        super().__init__("Ichimoku")

    def evaluate(self, symbol: str, history: List[dict], price: float) -> Optional[Signal]:
        highs = [h["high"] for h in history]
        lows = [h["low"] for h in history]
        closes = [h["close"] for h in history]
        tenkan, kijun, senkou_a, senkou_b = ichimoku(highs, lows, closes)
        if not tenkan or not kijun or tenkan[-1] is None or kijun[-1] is None:
            return None
        if tenkan[-1] > kijun[-1] and price > kijun[-1]:
            return Signal(symbol, "BUY", confidence=0.40, reason="Ichimoku bullish TK cross")
        if tenkan[-1] < kijun[-1] and price < kijun[-1]:
            return Signal(symbol, "SELL", confidence=0.40, reason="Ichimoku bearish TK cross")
        return None


class TrendFollowingStrategy(Strategy):
    def __init__(self, fast_period: int = 50, slow_period: int = 200):
        super().__init__(f"TrendFollow_{fast_period}_{slow_period}")
        self.fast_period = fast_period
        self.slow_period = slow_period

    def evaluate(self, symbol: str, history: List[dict], price: float) -> Optional[Signal]:
        closes = [h["close"] for h in history]
        if len(closes) < self.slow_period + 2:
            return None
        fast = sma(closes, self.fast_period)
        slow = sma(closes, self.slow_period)
        if fast[-1] is None or slow[-1] is None or fast[-2] is None or slow[-2] is None:
            return None
        if fast[-2] <= slow[-2] and fast[-1] > slow[-1]:
            swing_low = min(h["low"] for h in history[-20:])
            stop_dist = (price - swing_low) / price if price > swing_low > 0 else 0.02
            return Signal(symbol, "BUY", confidence=0.75,
                          reason=f"GoldenCross SL@{stop_dist:.1%} R2")
        if fast[-2] >= slow[-2] and fast[-1] < slow[-1]:
            swing_high = max(h["high"] for h in history[-20:])
            stop_dist = (swing_high - price) / price if swing_high > price else 0.02
            return Signal(symbol, "SELL", confidence=0.75,
                          reason=f"DeathCross SL@{stop_dist:.1%} R2")
        return None


class StrategyEngine:
    def __init__(self):
        self.strategies: List[Strategy] = [
            MovingAverageCrossover(10, 30),
            MovingAverageCrossover(20, 50),
            RSIStrategy(14, 30, 70),
            RSIStrategy(7, 25, 75),
            MACDStrategy(12, 26, 9),
            BollingerBandsStrategy(20, 2),
            VWAPStrategy(0.015),
            MomentumStrategy(10, 0.03),
            MomentumStrategy(20, 0.05),
            ADXStrategy(14, 25),
            IchimokuStrategy(),
            TrendFollowingStrategy(50, 200),
        ]
        self.signal_history: Dict[str, List[Signal]] = {}
        self.symbol_signals: Dict[str, List[tuple]] = {}
        self.min_confidence = 0.30

    def evaluate_all(self, symbol: str, history: List[dict], price: float) -> List[Signal]:
        signals = []
        for strat in self.strategies:
            try:
                sig = strat.evaluate(symbol, history, price)
                if sig and sig.confidence >= self.min_confidence:
                    signals.append(sig)
            except Exception:
                pass
        return signals

    def get_consensus(self, symbol: str, history: List[dict], price: float) -> Optional[Signal]:
        signals = self.evaluate_all(symbol, history, price)
        if not signals:
            return None
        buy_signals = [s for s in signals if s.action == "BUY"]
        sell_signals = [s for s in signals if s.action == "SELL"]
        buy_confidence = sum(s.confidence for s in buy_signals) / max(len(buy_signals), 1)
        sell_confidence = sum(s.confidence for s in sell_signals) / max(len(sell_signals), 1)
        buy_adj = len(buy_signals) / max(len(self.strategies), 1)
        sell_adj = len(sell_signals) / max(len(self.strategies), 1)
        buy_score = buy_confidence * (0.5 + 0.5 * buy_adj)
        sell_score = sell_confidence * (0.5 + 0.5 * sell_adj)
        threshold = 0.25
        if buy_score > threshold and buy_score > sell_score:
            reasons = ", ".join(s.reason for s in buy_signals[:3])
            sig = Signal(symbol, "BUY", confidence=round(buy_score, 2),
                         reason=reasons)
            self.symbol_signals.setdefault(symbol, []).append(sig)
            self.signal_history.setdefault(symbol, []).append(sig)
            return sig
        if sell_score > threshold and sell_score > buy_score:
            reasons = ", ".join(s.reason for s in sell_signals[:3])
            sig = Signal(symbol, "SELL", confidence=round(sell_score, 2),
                         reason=reasons)
            self.symbol_signals.setdefault(symbol, []).append(sig)
            self.signal_history.setdefault(symbol, []).append(sig)
            return sig
        return None

    def get_strategy_performance(self) -> List[dict]:
        results = []
        for strat in self.strategies:
            results.append({
                "name": strat.name,
                "class": type(strat).__name__,
            })
        return results
