#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import pandas as pd
import numpy as np

"""
# ============================================================
# Indicator: Hull Suite by InSilico
# ============================================================
"""

def _wma(s: pd.Series, n: int) -> pd.Series:
    n = max(int(n), 1)
    w = np.arange(1, n + 1, dtype=float)
    return s.rolling(n).apply(lambda x: np.dot(x, w) / w.sum(), raw=True)

def _ema(s: pd.Series, n: int) -> pd.Series:
    n = max(int(n), 1)
    arr = s.to_numpy(dtype=float)
    out = np.full(len(arr), np.nan)
    valid = np.where(~np.isnan(arr))[0]
    if len(valid) < n:
        return pd.Series(out, index=s.index)
    start = valid[0] + n - 1
    out[start] = arr[valid[0]:start + 1].mean()
    alpha = 2.0 / (n + 1)
    for i in range(start + 1, len(arr)):
        out[i] = alpha * arr[i] + (1 - alpha) * out[i - 1] if not np.isnan(arr[i]) else np.nan
    return pd.Series(out, index=s.index)

def _hma(src: pd.Series, length: float) -> pd.Series:
    return _wma(
        2 * _wma(src, int(length / 2)) - _wma(src, int(length)),
        int(round(np.sqrt(length))),
    )

def _ehma(src: pd.Series, length: float) -> pd.Series:
    return _ema(
        2 * _ema(src, int(length / 2)) - _ema(src, int(length)),
        int(round(np.sqrt(length))),
    )

def _thma(src: pd.Series, length: float) -> pd.Series:
    return _wma(
        _wma(src, int(length / 3)) * 3 - _wma(src, int(length / 2)) - _wma(src, int(length)),
        int(length),
    )

def _hull(src: pd.Series, mode: str, length: int) -> pd.Series:
    mode = mode.lower()
    if mode == 'hma':
        return _hma(src, length)
    if mode == 'ehma':
        return _ehma(src, length)
    if mode == 'thma':
        return _thma(src, length / 2)
    raise ValueError("mode must be one of 'Hma', 'Thma', 'Ehma'")

def hull_indicator(
    df: pd.DataFrame,
    src_col: str = 'close',
    # 'Hma' | 'Thma' | 'Ehma'
    mode: str = 'Hma',
    length: int = 55,
    length_mult: float = 1.0,
    use_htf: bool = False,
    htf: str = 'W',
) -> pd.DataFrame:
    """
                  code  open  high   low  close      volume        amount  turnover_rate  hull_mhull  hull_shull hull_trend hull_signal
    date
    2026-08-13  600516  5.20  5.43  5.17   5.35  1081245.12  5.772775e+08         2.6857    4.947227    4.944740       bull         buy
    2026-08-14  600516  5.33  5.45  5.27   5.29   708641.50  3.786579e+08         1.7602    4.958952    4.941587       bull          no
    2026-10-09  600516  5.27  5.41  5.26   5.39   503319.18  2.698326e+08         1.2502    5.390680    5.380966       bull          no
    2026-10-12  600516  5.34  5.38  5.22   5.24   435914.01  2.307160e+08         1.0828    5.391706    5.385849       bull          no
    2026-10-13  600516  5.16  5.28  5.09   5.25   379712.81  1.966687e+08         0.9432    5.390018    5.390680       bear        sell
    2026-10-14  600516  5.24  5.42  5.23   5.26   373069.02  1.984702e+08         0.9267    5.386643    5.391706       bear          no
    """
    df = df.copy()

    if not isinstance(df.index, pd.DatetimeIndex):
        if 'date' not in df.columns:
            raise ValueError("The DataFrame has no 'date' column and no datetime index")
        df['date'] = pd.to_datetime(df['date'])
        df.set_index('date', inplace=True)

    src = df[src_col].astype(float)
    n = int(length * length_mult)

    if use_htf:
        htf_src = src.resample(htf).last().dropna()
        htf_hull = _hull(htf_src, mode, n).shift(1)
        hull = htf_hull.reindex(df.index, method='ffill')
    else:
        hull = _hull(src, mode, n)

    mhull = hull
    shull = hull.shift(2)

    cross_up = (mhull > shull) & (mhull.shift(1) <= shull.shift(1))
    cross_dn = (shull > mhull) & (shull.shift(1) <= mhull.shift(1))

    signal = pd.Series('no', index=df.index)
    signal = signal.mask(cross_up, 'buy').mask(cross_dn, 'sell')

    trend = pd.Series(np.where(mhull > shull, 'bull', 'bear'), index=df.index)
    trend = trend.where(shull.notna(), other=np.nan)

    df['hull_mhull'] = mhull
    df['hull_shull'] = shull
    df['hull_trend'] = trend
    df['hull_signal'] = signal

    return df

if __name__ == '__main__':
    from core.util.func import debug_indicator
    debug_indicator(hull_indicator, symbol="600516", start_date="20250101", end_date="20261216")
