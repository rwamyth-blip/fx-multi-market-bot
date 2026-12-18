"""
global_scan.py — สแกนสัญญาณข้ามตลาดโลก
จัดการ: adjusted price, gap ข้ามคืน, liquidity, beta-neutral, FDR ข้าม universe
"""
from __future__ import annotations
import numpy as np
import pandas as pd

# รองรับทั้งการ import แบบ package (Debugdiff.global_scan) และแบบ bare (global_scan)
try:
    from Debugdiff.de_core import (ou_signal, hurst_regime, jump_signal,
                                   vol_regime, complexity_gate)
except ImportError:
    from de_core import (ou_signal, hurst_regime, jump_signal,
                         vol_regime, complexity_gate)

EPS = 1e-12

EXCHANGE_TZ = {
    'US': 'America/New_York', 'TH': 'Asia/Bangkok', 'JP': 'Asia/Tokyo',
    'HK': 'Asia/Hong_Kong',  'UK': 'Europe/London', 'DE': 'Europe/Berlin',
    'IN': 'Asia/Kolkata',    'AU': 'Australia/Sydney', 'SG': 'Asia/Singapore',
}


# ------------------------------------------------------------------
# 1) ทำความสะอาดข้อมูล — สำคัญที่สุดสำหรับหุ้น
# ------------------------------------------------------------------
def clean_equity_ohlcv(df, adj_col='adj_close', split_th=0.25, verbose=False):
    """
    - ใช้ adjusted price เสมอ (split 1:2 ที่ไม่ปรับ = แท่ง -50% ปลอม)
    - ตรวจ split/ข้อมูลเสียที่หลงเหลือ
    - ตัดแท่งที่ราคาไม่ขยับและไม่มี volume (วันหยุด/halt)
    """
    d = df.copy()
    d.columns = [c.lower() for c in d.columns]

    if adj_col in d.columns and 'close' in d.columns:
        ratio = (d[adj_col] / d['close'].replace(0, np.nan)).ffill().bfill()
        for c in ('open', 'high', 'low', 'close'):
            if c in d.columns:
                d[c] = d[c] * ratio
        if 'volume' in d.columns:
            d['volume'] = d['volume'] / ratio.replace(0, np.nan)

    r = np.log(d['close'] / d['close'].shift(1))
    susp = r.abs() > split_th
    if susp.any():
        if verbose:
            print(f"  พบแท่งต้องสงสัย split/bad-tick {int(susp.sum())} แท่ง")
        d.loc[susp, 'suspect'] = True
    d['suspect'] = d.get('suspect', pd.Series(False, index=d.index)).fillna(False)

    if 'volume' in d.columns:
        halt = (d['high'] == d['low']) & (d['volume'].fillna(0) <= 0)
        d = d.loc[~halt]

    d['gap'] = d['open'] / d['close'].shift(1) - 1.0
    return d.dropna(subset=['open', 'high', 'low', 'close'])


def liquidity_ok(df, min_adv_usd=2e6, fx_rate=1.0, lookback=20):
    """ADV เป็นสกุล USD — กันหุ้นที่เทรดไม่ได้จริง"""
    if 'volume' not in df.columns or len(df) < lookback:
        return False, 0.0
    adv = float((df['close'] * df['volume']).tail(lookback).median() * fx_rate)
    return adv >= min_adv_usd, adv


# ------------------------------------------------------------------
# 2) Triple barrier ที่รู้จัก gap  <-- ต่างจากเวอร์ชัน FX
# ------------------------------------------------------------------
def gap_aware_labels(df, horizon=10, tp_atr=2.0, sl_atr=1.0,
                     cost_bps=10.0, atr_n=14):
    """
    ถ้าราคาเปิด gap ทะลุ SL -> fill ที่ราคาเปิด (ขาดทุนมากกว่า 1R)
    เวอร์ชัน FX ที่สมมติ fill ที่ SL เป๊ะ จะให้ผลดีเกินจริงกับหุ้น
    """
    d = df.copy()
    tr = pd.concat([d['high'] - d['low'],
                    (d['high'] - d['close'].shift(1)).abs(),
                    (d['low'] - d['close'].shift(1)).abs()], axis=1).max(axis=1)
    d['ATR'] = tr.ewm(alpha=1 / atr_n, adjust=False).mean()

    o = d['open'].to_numpy(float); h = d['high'].to_numpy(float)
    l = d['low'].to_numpy(float);  c = d['close'].to_numpy(float)
    a = d['ATR'].to_numpy(float);  n = len(c)
    cost = cost_bps / 1e4
    RL = np.full(n, np.nan); RS = np.full(n, np.nan)

    for i in range(n - horizon - 1):
        if not (a[i] > 0):
            continue
        e = c[i]
        risk = sl_atr * a[i]
        cost_r = (cost * e) / risk
        for sign, store in ((1, RL), (-1, RS)):
            tp = e + sign * tp_atr * a[i]
            sl = e - sign * risk
            r = np.nan
            for j in range(i + 1, i + 1 + horizon):
                if sign > 0:
                    if o[j] <= sl: r = (o[j] - e) / risk; break     # gap ทะลุ
                    if l[j] <= sl: r = -1.0;              break
                    if h[j] >= tp: r = tp_atr / sl_atr;   break
                else:
                    if o[j] >= sl: r = (e - o[j]) / risk; break
                    if h[j] >= sl: r = -1.0;              break
                    if l[j] <= tp: r = tp_atr / sl_atr;   break
            if np.isnan(r):
                r = sign * (c[i + horizon] - e) / risk
            store[i] = r - cost_r
    d['R_long'], d['R_short'] = RL, RS
    return d


# ------------------------------------------------------------------
# 3) Beta-neutral — กันสัญญาณที่จริง ๆ คือดัชนี
# ------------------------------------------------------------------
def beta_neutral_returns(stock_close, index_close, window=120):
    """r_resid = r_stock - beta * r_index (beta แบบ rolling, causal)"""
    rs = np.log(stock_close / stock_close.shift(1))
    ri = np.log(index_close.reindex(stock_close.index).ffill()).diff()
    cov = rs.rolling(window).cov(ri)
    var = ri.rolling(window).var()
    beta = (cov / var.replace(0, np.nan)).shift(1)      # shift = ใช้ beta อดีต
    return rs - beta * ri, beta


# ------------------------------------------------------------------
# 4) สัญญาณรวมต่อหนึ่งสินทรัพย์
# ------------------------------------------------------------------
DEFAULT_W = {'ou': 0.35, 'jump': 0.20, 'hurst_align': 0.25, 'vol': 0.20}

def asset_signal(df, weights=None, ou_window=200, use_gate=True):
    """
    ผสมเฉพาะสัญญาณที่ผ่านคัดกรอง แล้ว renormalize ตามตัวที่ 'มีชีวิต' จริง
    (แก้ dead-weight dilution ที่จุดกำเนิด)
    """
    w = {**DEFAULT_W, **(weights or {})}
    out = {'signal': 0, 'score': 0.0, 'confidence': 0.0, 'parts': {}}

    if use_gate:
        ok, pe = complexity_gate(df)
        out['parts']['perm_entropy'] = round(pe, 4) if np.isfinite(pe) else None
        if not ok:
            out['reason'] = 'ตลาดสุ่มเกินไป (PE สูง)'
            return out

    hreg, H = hurst_regime(df)
    ous, ouc = ou_signal(df, window=ou_window)
    js,  jc  = jump_signal(df)
    vreg, vr = vol_regime(df)

    live, num = 0.0, 0.0

    # OU มีความหมายเฉพาะตอน anti-persistent
    if ous != 0 and hreg <= 0:
        num += w['ou'] * ous * ouc; live += w['ou']
    if js != 0:
        num += w['jump'] * js * jc; live += w['jump']
    # Hurst trending -> ตามโมเมนตัมล่าสุด
    if hreg == 1:
        mom = np.sign(df['close'].iloc[-1] - df['close'].iloc[-11]) \
              if len(df) > 11 else 0
        if mom != 0:
            num += w['hurst_align'] * mom * min(1.0, abs(H - 0.5) * 4); live += w['hurst_align']
    # vol หดตัว = เตรียม breakout -> ขยาย confidence ไม่ให้ทิศ
    conf_mult = 1.15 if vreg == -1 else (0.85 if vreg == 1 else 1.0)

    score = (num / live) if live > EPS else 0.0
    out.update(
        signal=int(np.sign(score)) if abs(score) >= 0.25 else 0,
        score=round(float(score), 4),
        confidence=round(float(min(1.0, abs(score) * conf_mult)), 4),
        parts={**out['parts'], 'H': round(H, 3) if np.isfinite(H) else None,
               'hurst_regime': hreg, 'ou': (ous, round(ouc, 3)),
               'jump': (js, round(jc, 3)), 'vol_regime': vreg,
               'live_weight_frac': round(live / sum(w.values()), 3)},
    )
    return out


# ------------------------------------------------------------------
# 5) สแกนทั้ง universe + FDR
# ------------------------------------------------------------------
def bh_fdr(p, alpha=0.05):
    p = np.asarray(p, float)
    out = np.full(len(p), np.nan)
    idx = np.where(np.isfinite(p))[0]
    if not len(idx):
        return out
    order = idx[np.argsort(p[idx])]
    m, prev = len(order), 1.0
    for r in range(m - 1, -1, -1):
        prev = min(prev, p[order[r]] * m / (r + 1))
        out[order[r]] = min(prev, 1.0)
    return out


def scan_universe(data: dict, index_data: dict | None = None,
                  min_adv_usd=2e6, min_bars=300, weights=None, verbose=True):
    """
    data       : {symbol: DataFrame(ohlcv)}
    index_data : {symbol: DataFrame ของดัชนีอ้างอิง} สำหรับ beta-neutral
    """
    rows = []
    for sym, raw in data.items():
        try:
            d = clean_equity_ohlcv(raw)
            if len(d) < min_bars:
                rows.append({'symbol': sym, 'status': 'ข้อมูลสั้นเกินไป'}); continue
            liq, adv = liquidity_ok(d, min_adv_usd)
            if not liq:
                rows.append({'symbol': sym, 'status': f'สภาพคล่องต่ำ (ADV {adv:,.0f})'}); continue

            res = asset_signal(d, weights)
            beta = np.nan
            if index_data and sym in index_data:
                _, b = beta_neutral_returns(d['close'], index_data[sym]['close'])
                beta = float(b.iloc[-1]) if np.isfinite(b.iloc[-1]) else np.nan

            rows.append({
                'symbol': sym, 'status': 'ok',
                'signal': res['signal'], 'score': res['score'],
                'confidence': res['confidence'], 'beta': beta,
                'adv_usd': adv, 'last': float(d['close'].iloc[-1]),
                **{f'p_{k}': v for k, v in res['parts'].items()
                   if isinstance(v, (int, float, type(None)))},
            })
        except Exception as e:
            rows.append({'symbol': sym, 'status': f'ERR {type(e).__name__}: {e}'})

    out = pd.DataFrame(rows)
    ok = out[out['status'] == 'ok'].copy()
    if len(ok):
        # p-value โดยประมาณจาก |score| เทียบการกระจายใน universe (สองหาง)
        s = ok['score'].to_numpy()
        rank = pd.Series(np.abs(s)).rank(pct=True).to_numpy()
        ok['p_cross'] = np.clip(1.0 - rank, 1.0 / max(len(s), 1), 1.0)
        ok['q_cross'] = bh_fdr(ok['p_cross'].to_numpy())
        ok['SELECT'] = (ok['q_cross'] < 0.10) & (ok['signal'] != 0)
        ok = ok.sort_values(['SELECT', 'confidence'], ascending=[False, False])

    if verbose:
        n_ok = len(ok); n_sel = int(ok['SELECT'].sum()) if len(ok) else 0
        print(f"\nสแกน {len(out)} สินทรัพย์ | ผ่านตัวกรอง {n_ok} | เลือก {n_sel}")
        bad = out[out['status'] != 'ok']
        if len(bad):
            print(bad['status'].value_counts().head(5).to_string())
        if n_sel:
            cols = ['symbol', 'signal', 'score', 'confidence', 'beta', 'adv_usd']
            print(ok[ok['SELECT']][cols].head(20).to_string(index=False))
    return ok, out