import numpy as np
from typing import List, Optional


def sma(data: List[float], period: int) -> List[Optional[float]]:
    if len(data) < period:
        return [None] * len(data)
    result = [None] * (period - 1)
    for i in range(period - 1, len(data)):
        result.append(sum(data[i - period + 1:i + 1]) / period)
    return result


def ema(data: List[float], period: int) -> List[Optional[float]]:
    if len(data) < 1:
        return []
    multiplier = 2 / (period + 1)
    result = [None] * (period - 1)
    if len(data) >= period:
        init_sma = sum(data[:period]) / period
        result.append(init_sma)
        for i in range(period, len(data)):
            result.append((data[i] - result[-1]) * multiplier + result[-1])
    return result


def rsi(data: List[float], period: int = 14) -> List[Optional[float]]:
    if len(data) < period + 1:
        return [None] * len(data)
    result = [None] * period
    gains, losses = [], []
    for i in range(1, period + 1):
        diff = data[i] - data[i - 1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        result.append(100.0)
    else:
        rs = avg_gain / avg_loss
        result.append(100 - 100 / (1 + rs))
    for i in range(period + 1, len(data)):
        diff = data[i] - data[i - 1]
        gain = max(diff, 0)
        loss = max(-diff, 0)
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period
        if avg_loss == 0:
            result.append(100.0)
        else:
            rs = avg_gain / avg_loss
            result.append(100 - 100 / (1 + rs))
    return result


def macd(data: List[float], fast: int = 12, slow: int = 26, signal: int = 9):
    fast_ema = ema(data, fast)
    slow_ema = ema(data, slow)
    macd_line = []
    for i in range(len(data)):
        if fast_ema[i] is None or slow_ema[i] is None:
            macd_line.append(None)
        else:
            macd_line.append(fast_ema[i] - slow_ema[i])
    valid = [x for x in macd_line if x is not None]
    signal_line = ema(valid, signal) if valid else []
    sig_idx = 0
    histogram = []
    for i in range(len(data)):
        if macd_line[i] is None:
            histogram.append(None)
        elif sig_idx < len(signal_line) and signal_line[sig_idx] is not None:
            histogram.append(macd_line[i] - signal_line[sig_idx])
            sig_idx += 1
        else:
            histogram.append(None)
    return macd_line, signal_line, histogram


def bollinger_bands(data: List[float], period: int = 20, num_std: float = 2):
    middle = sma(data, period)
    bands = []
    for i in range(len(data)):
        if middle[i] is None:
            bands.append((None, None, None))
        else:
            slice_data = data[max(0, i - period + 1):i + 1]
            std = np.std(slice_data)
            bands.append((
                round(middle[i] - num_std * std, 2),
                round(middle[i], 2),
                round(middle[i] + num_std * std, 2)
            ))
    return bands


def atr(high: List[float], low: List[float], close: List[float], period: int = 14) -> List[Optional[float]]:
    if len(close) < 2:
        return [None] * len(close)
    tr_values = [None]
    for i in range(1, len(close)):
        tr = max(
            high[i] - low[i],
            abs(high[i] - close[i - 1]),
            abs(low[i] - close[i - 1])
        )
        tr_values.append(tr)
    return sma([x for x in tr_values if x is not None], period)


def vwap(high: List[float], low: List[float], close: List[float], volume: List[int]) -> List[float]:
    result = []
    cum_pv = 0
    cum_vol = 0
    for i in range(len(close)):
        tp = (high[i] + low[i] + close[i]) / 3
        cum_pv += tp * volume[i]
        cum_vol += volume[i]
        result.append(cum_pv / cum_vol if cum_vol > 0 else close[i])
    return result


def stochastic(high: List[float], low: List[float], close: List[float], k_period: int = 14, d_period: int = 3):
    k_values = [None] * (k_period - 1)
    for i in range(k_period - 1, len(close)):
        hh = max(high[i - k_period + 1:i + 1])
        ll = min(low[i - k_period + 1:i + 1])
        if hh - ll == 0:
            k_values.append(50)
        else:
            k_values.append((close[i] - ll) / (hh - ll) * 100)
    valid_k = [x for x in k_values if x is not None]
    d_values = [None] * (len(data) - len(valid_k)) if 'data' in dir() else []
    d_values = sma(valid_k, d_period) if len(valid_k) >= d_period else [None] * len(valid_k)
    while len(d_values) < len(valid_k):
        d_values.insert(0, None)
    return k_values, d_values


def obv(close: List[float], volume: List[int]) -> List[float]:
    result = [0]
    for i in range(1, len(close)):
        if close[i] > close[i - 1]:
            result.append(result[-1] + volume[i])
        elif close[i] < close[i - 1]:
            result.append(result[-1] - volume[i])
        else:
            result.append(result[-1])
    return result


def ichimoku(high: List[float], low: List[float], close: List[float]):
    tenkan_period = 9
    kijun_period = 26
    senkou_b_period = 52
    displacement = 26
    tenkan = []
    kijun = []
    senkou_a = []
    senkou_b = []
    for i in range(len(close)):
        if i >= tenkan_period - 1:
            tenkan.append((max(high[i - tenkan_period + 1:i + 1]) + min(low[i - tenkan_period + 1:i + 1])) / 2)
        else:
            tenkan.append(None)
        if i >= kijun_period - 1:
            kijun.append((max(high[i - kijun_period + 1:i + 1]) + min(low[i - kijun_period + 1:i + 1])) / 2)
        else:
            kijun.append(None)
        if tenkan[-1] is not None and kijun[-1] is not None:
            senkou_a.append((tenkan[-1] + kijun[-1]) / 2)
        else:
            senkou_a.append(None)
        if i >= senkou_b_period - 1:
            senkou_b.append((max(high[i - senkou_b_period + 1:i + 1]) + min(low[i - senkou_b_period + 1:i + 1])) / 2)
        else:
            senkou_b.append(None)
    return tenkan, kijun, senkou_a, senkou_b


def adx(high: List[float], low: List[float], close: List[float], period: int = 14) -> List[Optional[float]]:
    if len(close) < period + 1:
        return [None] * len(close)
    tr = [0]
    plus_dm = [0]
    minus_dm = [0]
    for i in range(1, len(close)):
        tr.append(max(high[i] - low[i], abs(high[i] - close[i - 1]), abs(low[i] - close[i - 1])))
        up_move = high[i] - high[i - 1]
        down_move = low[i - 1] - low[i]
        plus_dm.append(max(up_move, 0) if up_move > down_move and up_move > 0 else 0)
        minus_dm.append(max(down_move, 0) if down_move > up_move and down_move > 0 else 0)
    atr_val = sma(tr, period)
    plus_di_smooth = sma(plus_dm, period)
    minus_di_smooth = sma(minus_dm, period)
    dx = []
    for i in range(len(close)):
        if atr_val[i] is None or atr_val[i] == 0 or plus_di_smooth[i] is None or minus_di_smooth[i] is None:
            dx.append(None)
        else:
            pdi = 100 * plus_di_smooth[i] / atr_val[i]
            mdi = 100 * minus_di_smooth[i] / atr_val[i]
            if pdi + mdi == 0:
                dx.append(None)
            else:
                dx.append(100 * abs(pdi - mdi) / (pdi + mdi))
    valid_dx = [x for x in dx if x is not None]
    return sma(valid_dx, period) if len(valid_dx) >= period else [None] * len(dx)


def linear_regression_slope(data: List[float], period: int = 20) -> List[Optional[float]]:
    if len(data) < period:
        return [None] * len(data)
    result = [None] * (period - 1)
    x = np.arange(period)
    for i in range(period - 1, len(data)):
        y = data[i - period + 1:i + 1]
        slope = np.polyfit(x, y, 1)[0]
        result.append(slope)
    return result
