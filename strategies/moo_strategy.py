#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json

from conf.config import STRATEGY_CONFIG
from indicators.atd_indicator import atd_indicator
from indicators.stc_indicator import stc_indicator
from indicators.mfa_indicator import mfa_indicator
from indicators.rgf_indicator import rgf_indicator
from indicators.squeeze_momentum_indicator import squeeze_momentum_indicator
from indicators.support_resistance_indicator import support_resistance_indicator
from indicators.utb_indicator import utb_indicator
from indicators.atr_indicator import atr_indicator
from indicators.surf_indicator import surf_indicator
from indicators.stochastic_rsi_indicator import stochastic_rsi_indicator
from indicators.sma_indicator import sma_indicator
from indicators.tma_indicator import tma_indicator
from indicators.trend_target_ribbon_indicator import trend_target_ribbon_indicator

from core.util.func import get_sequence_values, get_anchor_stats

_TF_MAP = {
    "1d": "d",
    "1w": "w",
    "1m": "m",
    "1wk": "w",
    "1mo": "m"
}

co_interval = STRATEGY_CONFIG.get("CO_INTERVAL")
uh_interval = STRATEGY_CONFIG.get("UH_INTERVAL")

if co_interval and uh_interval:
    raise ValueError(
        "CO_INTERVAL 和 UH_INTERVAL 同时配置，无法判断使用哪个"
    )
if not co_interval and not uh_interval:
    raise ValueError(
        "CO_INTERVAL 和 UH_INTERVAL 都没配置"
    )

tf = _TF_MAP.get(co_interval or uh_interval)

PARAM_SETS = [
    {
        "label": "参数一",
        # utb_indicator
        "key_value": 2,
        "atr_period": 14,
        "use_ha": False,
        # stc_indicator
        "stc_length": 80,
        "stc_fast_length": 27,
        "stc_slow_length": 50,
        "stc_factor": 0.5,
        # rgf_indicator
        "rgf_per": 14,
        "rgf_qty": 2.5,
        # atd_indicator
        "coeff": 1,
        "ap": 14,
        # support_resistance_indicator
        "srb_left": 10,
        "srb_right": 10,
        # squeeze_momentum_indicator
        "bb_length": 15,
        "bb_mult": 1.5,
        "kc_length": 15,
        "kc_mult": 1.2,
        "use_true_range": True,
        "min_sqz_bars": 4,
        # atr_indicator
        "atr_length": 14,
        "atr_mult": 1.0,
        # sma_indicator
        "n": 20,
        "cc": 1,
        "mix_stc_low": 30,
        "mix_recent": 30,
        "mix_mfa_value": 15,
        # tma_indicator
        "tma_fast_length": 5,
        "tma_slow_length": 8,
        "tma_vfactor": 0.618,
        # surf_indicator
        "timeframe": tf
    },
    {
        "label": "参数二",
        "key_value":2.5,
        "atr_period": 14,
        "use_ha": False,
        "stc_length": 80,
        "stc_fast_length": 27,
        "stc_slow_length": 50,
        "stc_factor": 0.5,
        "rgf_per": 14,
        "rgf_qty": 3.0,
        "coeff": 1,
        "ap": 14,
        "srb_left": 15,
        "srb_right": 15,
        "bb_length": 20,
        "bb_mult": 1.8,
        "kc_length": 20,
        "kc_mult": 1.5,
        "use_true_range": True,
        "min_sqz_bars": 4,
        "atr_length": 14,
        "atr_mult": 1.0,
        "n": 20,
        "cc": 1,
        "mix_stc_low": 30,
        "mix_recent": 30,
        "mix_mfa_value": 30,
        "tma_fast_length": 5,
        "tma_slow_length": 8,
        "tma_vfactor": 0.618,
        "timeframe": tf
    }
]

def compute_indicators(df, p):
    df = utb_indicator(df, key_value=p["key_value"], atr_period=p["atr_period"], use_ha=p["use_ha"])
    df = stc_indicator(df, stc_length=p["stc_length"], stc_fast_length=p["stc_fast_length"], stc_slow_length=p["stc_slow_length"], stc_factor=p["stc_factor"])
    df = rgf_indicator(df, rgf_per=p["rgf_per"], rgf_qty=p["rgf_qty"])
    df = atd_indicator(df, coeff=p["coeff"], ap=p["ap"])
    df = support_resistance_indicator(df, left_bars=p["srb_left"], right_bars=p["srb_right"])
    df = squeeze_momentum_indicator(df, length=p["bb_length"], mult=p["bb_mult"], length_kc=p["kc_length"], mult_kc=p["kc_mult"])
    df = atr_indicator(df, atr_length=p["atr_length"], atr_mult=p["atr_mult"])
    df = mfa_indicator(df)
    df = surf_indicator(df, timeframe=p["timeframe"])
    df = stochastic_rsi_indicator(df)
    df = sma_indicator(df, n=p["n"], cc=p["cc"])
    df = tma_indicator(df, tma_fast_length=p["tma_fast_length"], tma_slow_length=p["tma_slow_length"], tma_vfactor=p["tma_vfactor"])
    df = trend_target_ribbon_indicator(df)
    return df

def _make_result(final_row, pct, signal, symbol, strategy, label, parameters, **extra):
    base = {
        "日期": final_row.name.strftime('%Y-%m-%d %H:%M:%S'),
        "信号": signal,
        "代码": symbol,
        "现价": round(final_row['close'], 2),
        "涨幅": f"{pct * 100:.2f}%",
        "止损": round(final_row['atr_long_stop'], 2) if signal == 'Long' else round(final_row['atr_short_stop'], 2),
        "策略": strategy,
        "参组": label,
        "参数": json.dumps(parameters, ensure_ascii=False),
    }
    base.update(extra)
    return base

def _run_single_utb(df, symbol, p):
    try:
        pre_row = df.iloc[-2]
        cur_row = df.iloc[-1]

        pct = (cur_row['close'] / pre_row['close'] - 1) if pre_row['close'] != 0 else 0.0

        cond_buy = cur_row['utb_signal'] == 'buy'
        stc_buy = cur_row['stc'] < 25 and cur_row['stc_trend'] == 'bull'
        cond_sell = cur_row['utb_signal'] == 'sell'
        stc_sell = cur_row['stc'] > 75 and cur_row['stc_trend'] == 'bear'

        if cond_buy and stc_buy:
            signal = "Long"

        elif cond_sell and stc_sell:
            signal = "Short"

        else:
            return None

        parameters = {
            "utb": {"key_value": p["key_value"], "atr_period": p["atr_period"], "use_ha": p["use_ha"]},
            "stc": {"stc_length": p["stc_length"], "stc_fast_length": p["stc_fast_length"], "stc_slow_length": p["stc_slow_length"], "stc_factor": p["stc_factor"]},
            "atr": {"atr_length": p["atr_length"], "atr_mult": p["atr_mult"]}
        }

        return _make_result(cur_row, pct, signal, symbol, "utb", p["label"], parameters)

    except Exception as e:
        print(f"[utb:{p['label']}] {e}")

def _run_single_sqz(df, symbol, p):
    try:
        min_sqz_bars = p["min_sqz_bars"]

        cur_row = df.iloc[-1]
        pre_row = df.iloc[-2]

        srb_res = cur_row['srb_res']
        srb_sup = cur_row['srb_sup']

        cur_close = cur_row['close']
        pre_close = pre_row['close']
        pct = (cur_close / pre_close - 1) if pre_close != 0 else 0.0

        pre_sqz_status = pre_row['sqz_status']
        cur_sqz_status = cur_row['sqz_status']
        pre_sqz_hcolor = pre_row['sqz_hcolor']
        cur_sqz_hcolor = cur_row['sqz_hcolor']
        pre_sqz_id = pre_row['sqz_id']
        pre_sqz_hcolor_id = pre_row['sqz_hcolor_id']

        buy_cond_1 = (
            cur_sqz_hcolor == 'lime'
            and cur_sqz_status == 'off'
            and pre_sqz_status == 'on'
            and pre_sqz_id >= min_sqz_bars
        )
        buy_cond_2 = (
            cur_sqz_hcolor == 'lime'
            and pre_sqz_hcolor in ('maroon', 'green')
            and pre_sqz_status == 'off'
            and pre_sqz_id >= min_sqz_bars
            and pre_sqz_hcolor_id >= min_sqz_bars
        )
        buy_cond_3 = (
            (df.iloc[-min_sqz_bars:-1]['sqz_hcolor'] == 'lime').all()
            and (df.iloc[-min_sqz_bars:-1]['sqz_status'] == 'off').all()
            and pre_row['close'] < srb_res
        )

        close_t4 = df.iloc[-5]['close']
        close_t5 = df.iloc[-6]['close']
        close_t6 = df.iloc[-7]['close']
        up_res_count = sum([close_t4 > srb_res, close_t5 > srb_res, close_t6 > srb_res])

        if buy_cond_1 and up_res_count == 0:
            buy_release = '压力释放'
        elif buy_cond_2:
            buy_release = '一直释放'
        elif buy_cond_3:
            buy_release = '一直亮绿'
        else:
            buy_release = None

        sell_cond_1 = (
            cur_sqz_hcolor == 'red'
            and cur_sqz_status == 'off'
            and pre_sqz_status == 'on'
            and pre_sqz_id >= min_sqz_bars
        )
        sell_cond_2 = (
            cur_sqz_hcolor == 'red'
            and pre_sqz_hcolor in ('maroon', 'green')
            and pre_sqz_status == 'off'
            and pre_sqz_id >= min_sqz_bars
            and pre_sqz_hcolor_id >= min_sqz_bars
        )
        sell_cond_3 = (
            (df.iloc[-min_sqz_bars:-1]['sqz_hcolor'] == 'red').all()
            and (df.iloc[-min_sqz_bars:-1]['sqz_status'] == 'off').all()
            and pre_row['close'] > srb_sup
        )

        down_sup_count = sum([close_t4 < srb_sup, close_t5 < srb_sup, close_t6 < srb_sup])

        if sell_cond_1 and down_sup_count == 0:
            sell_release = '支撑释放'
        elif sell_cond_2:
            sell_release = '一直释放'
        elif sell_cond_3:
            sell_release = '一直亮红'
        else:
            sell_release = None

        if buy_release and cur_close >= srb_res:
            signal, release, srb_lab = 'Long', buy_release, 'res'
        elif sell_release and cur_close <= srb_sup:
            signal, release, srb_lab = 'Short', sell_release, 'sup'
        else:
            return None

        price_sequence, trend_sequence, pct_sequence = get_sequence_values(df, srb_lab)
        bars_since_anchor, range_pct = get_anchor_stats(df, srb_lab)

        parameters = {
            "sqz": {"bb_length": p["bb_length"], "bb_mult": p["bb_mult"], "kc_length": p["kc_length"], "kc_mult": p["kc_mult"], "min_sqz_bars": p["min_sqz_bars"]},
            "r&s": {"srb_left": p["srb_left"], "srb_right": p["srb_right"]},
            "atr": {"atr_length": p["atr_length"], "atr_mult": p["atr_mult"]},
        }

        return _make_result(
            cur_row,
            pct,
            signal,
            symbol,
            "sqz",
            p["label"],
            parameters,
            释放类型=release,
            支撑压力价格=price_sequence,
            支撑压力趋势=trend_sequence,
            支撑压力涨幅=pct_sequence,
            区间K线数量=bars_since_anchor,
            区间K线振幅=round(range_pct, 2)
        )

    except Exception as e:
        print(f"[sqz:{p['label']}] {e}")

def _run_single_mfa(df, symbol, p):
    try:
        pre_row = df.iloc[-2]
        cur_row = df.iloc[-1]

        pct = (cur_row['close'] / pre_row['close'] - 1) if pre_row['close'] != 0 else 0.0

        timeframe = p["timeframe"]

        if timeframe == 'd':
            utb_buy = cur_row['utb_signal'] == 'buy'
            cur_mfa_color = cur_row['mfa_color'] == 'green'
            cur_mfa_all = pre_row['mfa_all'] >= 3

            if not (utb_buy and cur_mfa_color and cur_mfa_all):
                return None

            signal = "Long"

        elif timeframe == 'w':
            cur_mfa_color = cur_row['mfa_color'] == 'green'
            pre_mfa_color = pre_row['mfa_color'] == 'red'
            pre_mfa_streak = pre_row['mfa_streak'] >= 2

            if not (cur_mfa_color and pre_mfa_color and pre_mfa_streak):
                return None

            signal = "Long"

        else:
            cur_mfa_color = cur_row['mfa_color'] == 'green'
            pre_mfa_color = pre_row['mfa_color'] == 'red'
            cur_mfa_all = cur_row['mfa_all'] >= 2

            if not (cur_mfa_color and pre_mfa_color and cur_mfa_all):
                return None

            signal = "Long"

        if timeframe in ("d", "w"):
            sma_period = 200
        elif timeframe == "m":
            sma_period = 46
        else:
            sma_period = 200

        sma_diff_pct = None
        if len(df) >= sma_period:
            sma_value = df['close'].rolling(window=sma_period).mean().iloc[-1]
            if sma_value and sma_value != 0:
                sma_diff_pct = round((cur_row['close'] - sma_value) / sma_value * 100, 2)

        parameters = {
            "mfa": {"mfa_all": int(cur_row['mfa_all'])}
        }

        return _make_result(
            cur_row,
            pct,
            signal,
            symbol,
           "mfa",
            p["label"],
            parameters,
            SMA=sma_period,
            相距SMA=sma_diff_pct
        )

    except Exception as e:
        print(f"[mfa:{p['label']}] {e}")

def _run_single_suf(df, symbol, p):
    try:
        if len(df) < 2:
            return None

        pre_row = df.iloc[-2]
        cur_row = df.iloc[-1]

        pct = (cur_row['close'] / pre_row['close'] - 1) if pre_row['close'] != 0 else 0.0

        pre_zone = pre_row.get('zone')
        cur_zone = cur_row.get('zone')

        if pre_zone == "accum" and cur_zone == 'no':
            signal = "Long"

        else:
            return None

        timeframe = p["timeframe"]
        if timeframe in ("d", "w"):
            sma_period = 200
        elif timeframe == "m":
            sma_period = 46
        else:
            sma_period = 200

        sma_diff_pct = None
        if len(df) >= sma_period:
            sma_value = df['close'].rolling(window=sma_period).mean().iloc[-1]
            if sma_value and sma_value != 0:
                sma_diff_pct = round((cur_row['close'] - sma_value) / sma_value * 100, 2)

        parameters = {
            "suf": {"timeframe": timeframe}
        }

        return _make_result(
            cur_row,
            pct,
            signal,
            symbol,
            "suf",
            p["label"],
            parameters,
            SMA=sma_period,
            相距SMA=sma_diff_pct
        )

    except Exception as e:
        print(f"[suf:{p.get('label')}] {e}")
        return None

def _run_single_mix(df, symbol, p):
    try:
        if len(df) < 2:
            return None

        pre_row = df.iloc[-2]
        cur_row = df.iloc[-1]

        pct = (cur_row['close'] / pre_row['close'] - 1) if pre_row['close'] != 0 else 0.0

        cur_sma_node = cur_row['sma_node'] == 'bull'
        cur_stc_low = cur_row['stc'] <= p['mix_stc_low']
        cur_t3_trend = cur_row['t3_trend'] == 'bull'

        recent = df.tail(p['mix_recent'])
        has_accum = (recent['zone'] == 'accum').any()
        has_mfa_high = (recent['mfa_value'] >= p['mix_mfa_value']).any()

        if cur_sma_node and cur_stc_low and cur_t3_trend and has_accum and has_mfa_high:
            signal = "Long"

        else:
            return None

        timeframe = p["timeframe"]
        if timeframe in ("d", "w"):
            sma_period = 200
        elif timeframe == "m":
            sma_period = 46
        else:
            sma_period = 200

        sma_diff_pct = None
        if len(df) >= sma_period:
            sma_value = df['close'].rolling(window=sma_period).mean().iloc[-1]
            if sma_value and sma_value != 0:
                sma_diff_pct = round((cur_row['close'] - sma_value) / sma_value * 100, 2)

        parameters = {
            "mix": {"timeframe": timeframe, "mix_stc_low": p["mix_stc_low"], "mix_recent": p["mix_recent"], "mix_mfa_value": p["mix_mfa_value"]}
        }
        return _make_result(
            cur_row,
            pct,
            signal,
            symbol,
            "mix",
            p["label"],
            parameters,
            SMA=sma_period,
            相距SMA=sma_diff_pct
        )

    except Exception as e:
        print(f"[mix:{p.get('label')}] {e}")
        return None

def _run_single_tma(df, symbol, p):
    try:
        if len(df) < 2:
            return None

        pre_row = df.iloc[-2]
        cur_row = df.iloc[-1]

        pct = (cur_row['close'] / pre_row['close'] - 1) if pre_row['close'] != 0 else 0.0

        pre_t3_trend_bear = pre_row['t3_trend'] == 'bear'
        cur_t3_trend_bull = cur_row['t3_trend'] == 'bull'
        cur_stc_low = cur_row['stc'] <= 30
        cur_stc_trend_bull = cur_row['stc_trend'] == 'bull'

        pre_t3_trend_bull = pre_row['t3_trend'] == 'bull'
        cur_t3_trend_bear = cur_row['t3_trend'] == 'bear'
        cur_stc_high = cur_row['stc'] >= 70
        cur_stc_trend_bear = cur_row['stc_trend'] == 'bear'

        if pre_t3_trend_bear and cur_t3_trend_bull and cur_stc_low and cur_stc_trend_bull:
            signal = "Long"

        elif pre_t3_trend_bull and cur_t3_trend_bear and cur_stc_high and cur_stc_trend_bear:
            signal = "Short"

        else:
            return None

        timeframe = p["timeframe"]
        if timeframe in ("d", "w"):
            sma_period = 200
        elif timeframe == "m":
            sma_period = 46
        else:
            sma_period = 200

        sma_diff_pct = None
        if len(df) >= sma_period:
            sma_value = df['close'].rolling(window=sma_period).mean().iloc[-1]
            if sma_value and sma_value != 0:
                sma_diff_pct = round((cur_row['close'] - sma_value) / sma_value * 100, 2)

        parameters = {
            "tma": {"timeframe": timeframe}
        }
        return _make_result(
            cur_row,
            pct,
            signal,
            symbol,
            "tma",
            p["label"],
            parameters,
            SMA=sma_period,
            相距SMA=sma_diff_pct
        )

    except Exception as e:
        print(f"[tma:{p.get('label')}] {e}")
        return None

def _run_single_ttr(df, symbol, p):
    try:
        if len(df) < 2:
            return None

        pre_row = df.iloc[-2]
        cur_row = df.iloc[-1]

        pct = (cur_row['close'] / pre_row['close'] - 1) if pre_row['close'] != 0 else 0.0

        con_buy = cur_row['ttr_signal'] == 'buy'
        cur_sell = cur_row['ttr_signal'] == 'sell'

        if con_buy:
            signal = "Long"
        elif cur_sell:
            signal = "Short"
        else:
            return None

        timeframe = p["timeframe"]
        if timeframe in ("d", "w"):
            sma_period = 200
        elif timeframe == "m":
            sma_period = 46
        else:
            sma_period = 200

        sma_diff_pct = None
        if len(df) >= sma_period:
            sma_value = df['close'].rolling(window=sma_period).mean().iloc[-1]
            if sma_value and sma_value != 0:
                sma_diff_pct = round((cur_row['close'] - sma_value) / sma_value * 100, 2)

        parameters = {
            "ttr": {"timeframe": timeframe}
        }
        return _make_result(
            cur_row,
            pct,
            signal,
            symbol,
            "ttr",
            p["label"],
            parameters,
            SMA=sma_period,
            相距SMA=sma_diff_pct
        )

    except Exception as e:
        print(f"[ttr:{p.get('label')}] {e}")
        return None

def _run_single(df, symbol, p):
    df = compute_indicators(df, p)
    runners = [_run_single_ttr, _run_single_utb, _run_single_sqz, _run_single_mfa, _run_single_suf, _run_single_mix, _run_single_tma]
    results = [fn(df, symbol, p) for fn in runners]
    return [r for r in results if r is not None]

def run_strategy(df, symbol):
    results = []
    for p in PARAM_SETS:
        res = _run_single(df.copy(), symbol, p)
        results.extend(res)
    return results