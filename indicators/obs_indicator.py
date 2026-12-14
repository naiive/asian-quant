
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import pandas as pd
import numpy as np

"""
# ============================================================
# Indicator: On Balance Volume Oscillator
# ============================================================
"""


def obs_oscillator(
    df: pd.DataFrame,
    length: int = 20
) -> pd.DataFrame:
    """
                  code   open   high    low  close       volume          amount  turnover_rate      stc stc_signal stc_trend
    date
    2025-01-03  600516 4.6900 4.7700 4.6000 4.6300  210825.0000   99131519.0000         0.5200   0.0000         no      bear
    2025-01-06  600516 4.6100 4.7500 4.6000 4.7200  240740.0000  113569569.0000         0.6000  50.0000        buy      bull
    2025-01-07  600516 4.7200 4.7400 4.6300 4.6800  175030.0000   82127962.0000         0.4300  75.0000         no      bull
    2025-01-08  600516 4.6600 4.6800 4.5000 4.5800  229863.0000  105543105.0000         0.5700  62.5000       sell      bear
    """
    df = df.copy()

    if not isinstance(df.index, pd.DatetimeIndex):
        if 'date' not in df.columns:
            raise ValueError("The DataFrame has no 'date' column and no datetime index")
        df['date'] = pd.to_datetime(df['date'])
        df.set_index('date', inplace=True)

    close = df['close'].to_numpy(dtype=float)
    volume = df['volume'].to_numpy(dtype=float)

    n = len(df)

    price_change = np.diff(close, prepend=np.nan)

    obv_volume = np.where(
        price_change > 0,
        volume,
        np.where(price_change < 0, -volume, 0.0)
    )

    obv = np.cumsum(obv_volume)

    def get_pine_ema(
        data: np.ndarray,
        period: int
    ) -> np.ndarray:

        alpha = 2.0 / (period + 1)

        result = np.full(len(data), np.nan)
        current_ema = np.nan

        for i in range(len(data)):

            value = data[i]

            if np.isnan(value):
                continue

            if np.isnan(current_ema):
                current_ema = value
            else:
                current_ema = (
                    alpha * value
                    + (1 - alpha) * current_ema
                )

            result[i] = current_ema

        return result

    obv_ema = get_pine_ema(obv, length)

    obv_osc = obv - obv_ema

    obv_trend = np.where(
        obv_osc > 0,
        'bull',
        'bear'
    )

    signals = ['no'] * n

    for i in range(1, n):

        if obv_trend[i] == 'bull' and obv_trend[i - 1] == 'bear':
            signals[i] = 'buy'

        elif obv_trend[i] == 'bear' and obv_trend[i - 1] == 'bull':
            signals[i] = 'sell'

    df['obv'] = obv
    df['obv_ema'] = obv_ema
    df['obv_osc'] = obv_osc

    df['obv_trend'] = obv_trend
    df['obv_signal'] = signals

    return df

if __name__ == "__main__":
    from core.util.func import debug_indicator
    debug_indicator(obs_oscillator, symbol="600516", start_date="20250101", end_date="20261116")