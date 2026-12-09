#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import pandas as pd
import numpy as np

"""
# ============================================================
# Indicator: Trend Target Ribbon [BOSWaves]
# ============================================================
"""

def _alma(s: pd.Series, length: int = 34, offset: float = 0.85, sigma: float = 6.0) -> pd.Series:
    length = max(int(length), 1)
    m = offset * (length - 1)
    s_width = length / sigma
    idx = np.arange(length, dtype=float)
    w = np.exp(-((idx - m) ** 2) / (2.0 * (s_width ** 2)))
    w /= w.sum()
    return s.rolling(length).apply(lambda x: np.dot(x, w), raw=True)

def _rma(s: pd.Series, length: int) -> pd.Series:
    length = max(int(length), 1)
    arr = s.to_numpy(dtype=float)
    out = np.full(len(arr), np.nan)
    valid = np.where(~np.isnan(arr))[0]
    if len(valid) < length:
        return pd.Series(out, index=s.index)
    start = valid[0] + length - 1
    out[start] = arr[valid[0]:start + 1].mean()
    alpha = 1.0 / length
    for i in range(start + 1, len(arr)):
        out[i] = alpha * arr[i] + (1.0 - alpha) * out[i - 1] if not np.isnan(arr[i]) else np.nan
    return pd.Series(out, index=s.index)

def _atr(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 14) -> pd.Series:
    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low - prev_close).abs(),
    ], axis=1).max(axis=1)
    return _rma(tr, length)

def trend_target_ribbon_indicator(
    df: pd.DataFrame,
    src_col: str = 'close',
    alma_len: int = 34,
    alma_offset: float = 0.85,
    alma_sigma: float = 6.0,
    dev_len: int = 34,
    dev_mult: float = 0.65,
    slope_len: int = 3,
    slope_min: float = 0.08,
    atr_len: int = 14,
    stop_lookback: int = 12,
    min_stop_atr: float = 0.75,
    max_stop_atr: float = 3.0,
) -> pd.DataFrame:
    """
                  code  open  high   low  close      volume        amount  turnover_rate ttr_trend ttr_signal  ttr_alma  ttr_ribbon_mid  ttr_ribbon_edge  ttr_entry    ttr_sl
    date
    2026-09-04  600516  5.22  5.27  5.18   5.21   355590.88  1.858349e+08         0.8832      bear         no  5.162823        5.186235         5.209647       5.40  6.647287
    2026-09-07  600516  5.19  5.21  5.16   5.18   280027.49  1.451429e+08         0.6956      bear         no  5.167716        5.191128         5.214540       5.40  6.647287
    2026-09-08  600516  5.17  5.31  5.16   5.26   451211.70  2.364247e+08         1.1208      bull        buy  5.177358        5.153763         5.130168       5.26  4.990000
    2026-09-09  600516  5.25  5.30  5.22   5.29   417263.03  2.197210e+08         1.0364      bull         no  5.189077        5.164921         5.140764       5.26  4.9900000
    2026-10-09  600516  5.27  5.41  5.26   5.39   503319.18  2.698326e+08         1.2502      bull         no  5.368655        5.330137         5.291618       5.26  4.990000
    2026-10-12  600516  5.34  5.38  5.22   5.24   435914.01  2.307160e+08         1.0828      bull         no  5.361369        5.322845         5.284320       5.26  4.990000
    2026-10-13  600516  5.16  5.28  5.09   5.25   379712.81  1.966687e+08         0.9432      bear       sell  5.352378        5.390885         5.429392       5.25  5.678668
    2026-10-14  600516  5.24  5.42  5.23   5.26   373069.02  1.984702e+08         0.9267      bear         no  5.342454        5.379805         5.417157       5.25  5.678668
    """
    df = df.copy()

    if not isinstance(df.index, pd.DatetimeIndex):
        if 'date' not in df.columns:
            raise ValueError("The DataFrame has no 'date' column and no datetime index")
        df['date'] = pd.to_datetime(df['date'])
        df.set_index('date', inplace=True)

    src = df[src_col].astype(float)
    high = df['high'].astype(float)
    low = df['low'].astype(float)
    close = df['close'].astype(float)

    alma = _alma(src, alma_len, alma_offset, alma_sigma)
    dev = src.rolling(dev_len).std(ddof=0)
    atr = _atr(high, low, close, atr_len)

    slope_score = pd.Series(np.where(atr > 0, (alma - alma.shift(slope_len)) / atr, 0.0), index=df.index)
    bull_setup = (slope_score > slope_min) & (close > alma + dev * dev_mult)
    bear_setup = (slope_score < -slope_min) & (close < alma - dev * dev_mult)

    struct_low = low.rolling(stop_lookback).min().shift(1)
    struct_high = high.rolling(stop_lookback).max().shift(1)

    n = len(df)
    trend_arr = np.zeros(n, dtype=int)
    signal_arr = np.full(n, 'no', dtype=object)
    entry_arr = np.full(n, np.nan)
    sl_arr = np.full(n, np.nan)

    close_v = close.to_numpy()
    atr_v = atr.to_numpy()
    bull_v = bull_setup.fillna(False).to_numpy()
    bear_v = bear_setup.fillna(False).to_numpy()
    s_low_v = struct_low.to_numpy()
    s_high_v = struct_high.to_numpy()

    curr_trend = 0
    entry_price = np.nan
    stop_price = np.nan

    for i in range(n):
        bull_flip = curr_trend != 1 and bull_v[i]
        bear_flip = curr_trend != -1 and bear_v[i]

        if bull_flip:
            curr_trend = 1
            signal_arr[i] = 'buy'
        elif bear_flip:
            curr_trend = -1
            signal_arr[i] = 'sell'

        trend_arr[i] = curr_trend

        if bull_flip or bear_flip:
            entry_price = close_v[i]
            pos_dir = curr_trend
            s_stop = s_low_v[i] if pos_dir == 1 else s_high_v[i]
            raw_risk = (entry_price - s_stop) if pos_dir == 1 else (s_stop - entry_price)

            cur_atr = atr_v[i] if not np.isnan(atr_v[i]) else 0.0
            min_risk = cur_atr * min_stop_atr
            max_risk = cur_atr * max_stop_atr
            if np.isnan(raw_risk):
                raw_risk = min_risk

            risk_dist = min(max(raw_risk, min_risk), max_risk)
            stop_price = entry_price - pos_dir * risk_dist

        if not np.isnan(entry_price):
            entry_arr[i] = entry_price
            sl_arr[i] = stop_price

    ribbon_edge = np.where(
        trend_arr == 1, alma - dev * 0.55,
        np.where(trend_arr == -1, alma + dev * 0.55, alma)
    )
    ribbon_mid = (alma + ribbon_edge) * 0.5

    df['ttr_trend'] = np.where(trend_arr == 1, 'bull', np.where(trend_arr == -1, 'bear', 'neutral'))
    df['ttr_signal'] = signal_arr
    df['ttr_alma'] = alma
    df['ttr_ribbon_mid'] = ribbon_mid
    df['ttr_ribbon_edge'] = ribbon_edge
    df['ttr_entry'] = entry_arr
    df['ttr_sl'] = sl_arr

    return df

if __name__ == '__main__':
    from core.util.func import debug_indicator
    debug_indicator(trend_target_ribbon_indicator, symbol="600516", start_date="20250101", end_date="20261216")