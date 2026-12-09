#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
from conf.config import STRATEGY_CONFIG
from indicators.trend_target_ribbon_indicator import trend_target_ribbon_indicator

def run_strategy(df, symbol):
    param_sets = [
        {
            "label": "ttr"
        }
    ]

    results = []
    for p in param_sets:
        res = _run_single(df.copy(), symbol, p)
        if res:
            results.append(res)
    return results if results else None

def _run_single(df, symbol, p):
    try:

        df = trend_target_ribbon_indicator(df)

        cur_row = df.iloc[-1]
        cond_buy = cur_row['ttr_signal'] == 'buy'

        if not cond_buy:
            return None

        final_row = df.iloc[-1]

        return {
            "日期": final_row.name.strftime('%Y-%m-%d') if hasattr(final_row.name, 'strftime') else str(final_row.name),
            "代码": symbol,
            "现价": round(final_row['close'], 2),
            "涨幅(%)": round(final_row['pct_chg'], 2) if 'pct_chg' in final_row else 0.0,
            "成交量": round(final_row['volume'], 0),
            "换手(%)": round(final_row['turnover_rate'], 2) if 'turnover_rate' in final_row else 0.0,
            "条件": STRATEGY_CONFIG.get("CN_LAST_DAY_CONDITION_CODES"),
            "参组": p["label"]
        }

    except Exception as e:
        print(f"[{symbol}] 策略异常: {e}")
        return None