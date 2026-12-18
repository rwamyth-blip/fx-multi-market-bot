"""
de_adapter.py — สะพานเชื่อม Debugdiff research stack เข้ากับ FX5.py

หน้าที่:
  1. ห่อ de_core / cost_model / global_scan ให้เป็น engine แบบเดียวกับ
     diffEq_forex / quantum_forex_engine (คืน dict ที่มี decision/score/confidence)
  2. แปลง DataFrame ของ FX5 (คอลัมน์ lowercase 'atr') ให้เข้ากับ cost_model
     ที่ต้องการคอลัมน์ 'ATR' ตัวใหญ่
  3. เปิด/ปิดแต่ละส่วนด้วย CONFIG flag + มี guard ไม่ให้พังทั้งบอท

หลักการออกแบบ (ตามบทเรียนจาก validation suite):
  - de_core ผ่าน validation 16/16 แล้ว -> ใช้ได้ แต่ต้องรู้ข้อจำกัด:
      * half-life ที่ N<500 และ theta<0.06 เชื่อถือไม่ได้ (Jensen bias)
      * permutation_entropy ต้องใช้ math.factorial (numpy>=2.0)
  - cost_model ใช้เป็น "ตัวกรอง" ไม่ใช่ "ตัวสร้างสัญญาณ":
      * ถ้า cost_R สูงจน edge ที่คาดไว้ (0.03-0.10R) จับไม่ได้ -> veto สัญญาณ
      * นี่คือหัวใจของ feasibility(): mde > cost_R*3 => ไม่คุ้มเทรด
  - global_scan ใช้กับหุ้น/ดัชนีเท่านั้น (ต้องมี adj_close)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# ---------- import Debugdiff modules (optional, มี guard) ----------
try:
    from Debugdiff.de_core import (
        fit_ou, ou_signal, dfa_hurst, hurst_regime,
        bns_jump_test, jump_signal, vol_regime,
        permutation_entropy, complexity_gate,
        diagnose_signal_panel, renormalize_weights,
    )
    DE_CORE_AVAILABLE = True
except ImportError:
    try:
        from de_core import (
            fit_ou, ou_signal, dfa_hurst, hurst_regime,
            bns_jump_test, jump_signal, vol_regime,
            permutation_entropy, complexity_gate,
            diagnose_signal_panel, renormalize_weights,
        )
        DE_CORE_AVAILABLE = True
    except ImportError:
        DE_CORE_AVAILABLE = False

try:
    from Debugdiff.cost_model import (
        FXCost, EquityCost, simulate_with_costs,
        breakeven_winrate, cost_vs_stop_width, cost_report, feasibility,
    )
    COST_MODEL_AVAILABLE = True
except ImportError:
    try:
        from cost_model import (
            FXCost, EquityCost, simulate_with_costs,
            breakeven_winrate, cost_vs_stop_width, cost_report, feasibility,
        )
        COST_MODEL_AVAILABLE = True
    except ImportError:
        COST_MODEL_AVAILABLE = False

try:
    from Debugdiff.global_scan import (
        clean_equity_ohlcv, liquidity_ok, gap_aware_labels,
        beta_neutral_returns, asset_signal, bh_fdr, scan_universe,
        DEFAULT_W,
    )
    GLOBAL_SCAN_AVAILABLE = True
except ImportError:
    try:
        from global_scan import (
            clean_equity_ohlcv, liquidity_ok, gap_aware_labels,
            beta_neutral_returns, asset_signal, bh_fdr, scan_universe,
            DEFAULT_W,
        )
        GLOBAL_SCAN_AVAILABLE = True
    except ImportError:
        GLOBAL_SCAN_AVAILABLE = False


# ==================================================================
# ค่า default ของ DE engine (ปรับได้ผ่าน CONFIG)
# ==================================================================
DE_DEFAULTS = {
    'ou_window': 200,
    'ou_z_entry': 1.5,
    'ou_hl_min': 2.0,
    'ou_hl_max': 60.0,
    'hurst_window': 256,
    'hurst_band': 0.05,
    'jump_window': 60,          # validation แนะนำ 30 (size@z=3 < 1%)
    'jump_z_th': 3.0,
    'pe_window': 256,
    'pe_max': None,             # None = calibrate อัตโนมัติจาก pe_null_mean()
                                # (0.96 คงที่ ปิดการเทรด 99.7% ของ iid ที่ N=256)
    'vol_short': 20,
    'vol_long': 100,
    # น้ำหนักภายใน DE engine (รวมกันได้ 1.0)
    'w_ou': 0.35,
    'w_jump': 0.20,
    'w_hurst': 0.25,
    'w_vol': 0.20,
    # เกณฑ์ตัดสิน
    'min_confidence': 40.0,
    'min_abs_score': 0.15,
}

# edge ที่คาดหวังได้จริงจากงานวิจัย (0.03-0.10R) — ใช้เป็นเพดานต้นทุน
# ถ้า cost_R > ค่านี้ = ต้นทุนกิน edge หมด -> ไม่ควรเทรด
CONFIG_EDGE_ASSUMED = 0.10


def _ensure_atr(df: pd.DataFrame, atr_col='atr', out_col='ATR',
                period=14) -> pd.DataFrame:
    """cost_model ต้องการคอลัมน์ 'ATR' ตัวใหญ่ แต่ FX5 สร้าง 'atr' ตัวเล็ก"""
    out = df.copy()
    if out_col in out.columns:
        return out
    if atr_col in out.columns:
        out[out_col] = out[atr_col]
        return out
    # คำนวณเองถ้าไม่มี
    h, l, c = out['high'], out['low'], out['close']
    tr = pd.concat([h - l, (h - c.shift()).abs(),
                    (l - c.shift()).abs()], axis=1).max(axis=1)
    out[out_col] = tr.ewm(alpha=1.0 / period, adjust=False).mean()
    return out


def _session_from_time(idx) -> str:
    """แปลง timestamp -> ชื่อ session ที่ cost_model รู้จัก"""
    try:
        h = pd.DatetimeIndex(idx).hour
    except Exception:
        return 'london'
    out = np.full(len(h), 'london', dtype=object)
    out[(h >= 0) & (h < 7)] = 'asia'
    out[(h >= 7) & (h < 12)] = 'london'
    out[(h >= 12) & (h < 16)] = 'overlap'
    out[(h >= 16) & (h < 21)] = 'ny'
    out[(h >= 21) | (h < 0)] = 'dead'
    return out


# ==================================================================
# 1) DE CORE ENGINE — สัญญาณจากสมการเชิงอนุพันธ์
# ==================================================================
class DECoreEngine:
    """รวม OU + Hurst + Jump + Vol + PE gate เป็น engine เดียว

    คืน dict แบบเดียวกับ diffEq_forex:
      {'decision': 'BUY'|'SELL'|'HOLD', 'total_score': float,
       'confidence': float, 'parts': {...}, 'reason': str}
    """

    def __init__(self, config: dict | None = None):
        self.cfg = dict(DE_DEFAULTS)
        if config:
            # FXCON5 ใช้ prefix 'de_' -> map เข้ามา
            for k in DE_DEFAULTS:
                for cand in (k, 'de_' + k):
                    if cand in config and config[cand] is not None:
                        self.cfg[k] = config[cand]
                        break
        self.available = DE_CORE_AVAILABLE

    def compute_weighted_score(self, df: pd.DataFrame) -> dict:
        """df ต้องมีคอลัมน์ close (และ high/low ถ้ามี)"""
        if not self.available:
            return {'decision': 'HOLD', 'total_score': 0.0,
                    'confidence': 0.0, 'parts': {}, 'reason': 'de_core unavailable'}

        c = self.cfg
        parts = {}
        reasons = []

        # --- gate 1: complexity (PE) ---
        try:
            ok_pe, pe = complexity_gate(df, window=c['pe_window'],
                                        pe_max=c['pe_max'])
        except Exception as e:
            ok_pe, pe = True, np.nan
            reasons.append(f'PE err:{e}')
        parts['pe'] = pe
        if not ok_pe:
            return {'decision': 'HOLD', 'total_score': 0.0, 'confidence': 0.0,
                    'parts': parts, 'reason': f'PE gate blocked (pe={pe:.3f})'}

        # --- gate 2: vol regime (ไม่บล็อก แต่ลดน้ำหนัก) ---
        try:
            vol_reg, vol_ratio = vol_regime(df, short=c['vol_short'],
                                            long=c['vol_long'])
        except Exception:
            vol_reg, vol_ratio = 'normal', 1.0
        parts['vol_regime'] = vol_reg
        parts['vol_ratio'] = vol_ratio

        # --- signal 1: OU mean reversion ---
        try:
            ou_sig, ou_conf = ou_signal(
                df, window=c['ou_window'], z_entry=c['ou_z_entry'],
                hl_min=c['ou_hl_min'], hl_max=c['ou_hl_max'])
        except Exception as e:
            ou_sig, ou_conf = 0, 0.0
            reasons.append(f'OU err:{e}')
        parts['ou'] = ou_sig

        # --- signal 2: jump ---
        try:
            jump_sig, jump_conf = jump_signal(df, window=c['jump_window'],
                                              z_th=c['jump_z_th'])
        except Exception as e:
            jump_sig, jump_conf = 0, 0.0
            reasons.append(f'jump err:{e}')
        parts['jump'] = jump_sig

        # --- signal 3: hurst regime (trend alignment) ---
        try:
            h_reg, h_val = hurst_regime(df, window=c['hurst_window'],
                                        band=c['hurst_band'])
        except Exception:
            h_reg, h_val = 'random', np.nan
        parts['hurst'] = h_val
        parts['hurst_regime'] = h_reg
        # H>0.5 = trending -> ตามแนวโน้ม ; H<0.5 = MR -> สวนแนวโน้ม
        hurst_sig = 0
        if np.isfinite(h_val):
            if h_reg == 'trending':
                hurst_sig = 1 if df['close'].iloc[-1] > df['close'].iloc[-11] else -1
            elif h_reg == 'mean_reverting':
                hurst_sig = -1 if df['close'].iloc[-1] > df['close'].iloc[-11] else 1
        parts['hurst_sig'] = hurst_sig

        # --- signal 4: vol regime (สูง = ลดความมั่นใจ) ---
        vol_sig = 0
        if vol_reg == 'high':
            vol_sig = 0          # vol สูง -> ไม่เพิ่มทิศทาง
        elif vol_reg == 'low':
            vol_sig = hurst_sig  # vol ต่ำ -> เชื่อ hurst มากขึ้น

        # --- รวมแบบถ่วงน้ำหนัก ---
        w = {'ou': c['w_ou'], 'jump': c['w_jump'],
             'hurst': c['w_hurst'], 'vol': c['w_vol']}
        raw = (ou_sig * w['ou'] + jump_sig * w['jump'] +
               hurst_sig * w['hurst'] + vol_sig * w['vol'])
        total_w = sum(w.values())
        score = raw / total_w if total_w > 0 else 0.0

        # confidence: ผสมความมั่นใจของ OU + ความชัดของ score
        conf = float(np.clip(
            0.5 * ou_conf * 100 + 0.5 * abs(score) * 100, 0.0, 100.0))

        if score > c['min_abs_score'] and conf >= c['min_confidence']:
            decision = 'BUY'
        elif score < -c['min_abs_score'] and conf >= c['min_confidence']:
            decision = 'SELL'
        else:
            decision = 'HOLD'

        return {'decision': decision, 'total_score': float(score),
                'confidence': conf, 'parts': parts,
                'reason': '; '.join(reasons) if reasons else 'ok'}


# ==================================================================
# 2) COST GATE — ตัวกรองความคุ้มทุน (หัวใจของ cost_model)
# ==================================================================
class CostGate:
    """ใช้ cost_model ตัดสินว่าสัญญาณคุ้มค่าธรรมเนียมหรือไม่

    หลักคิด: ถ้า cost_R (ต้นทุนต่อ 1R) สูงจน edge ที่คาดไว้ (0.03-0.10R)
    จับไม่ได้ -> veto สัญญาณนั้น (feasibility() คืน False)
    """

    def __init__(self, config: dict | None = None):
        self.cfg = config or {}
        self.available = COST_MODEL_AVAILABLE
        self.asset_type = self.cfg.get('cost_asset_type',
                                       self.cfg.get('asset_type', 'forex'))
        self._build_cost()

    def _build_cost(self):
        if not self.available:
            self.cost = None
            return
        if self.asset_type == 'forex':
            self.cost = FXCost(
                spread_by_session=self.cfg.get('spread_by_session', {
                    'asia': 1.8, 'london': 0.9, 'overlap': 0.8,
                    'ny': 1.1, 'dead': 3.5}),
                commission_usd_rt=self.cfg.get('cost_commission_usd_rt',
                                               self.cfg.get('commission_usd_rt', 7.0)),
                slip_stop_pips=self.cfg.get('cost_slip_stop_pips',
                                            self.cfg.get('slip_stop_pips', 0.8)),
            )
        else:
            self.cost = EquityCost(
                spread_bps=self.cfg.get('cost_spread_bps',
                                        self.cfg.get('spread_bps', 5.0)),
                commission_bps=self.cfg.get('cost_commission_bps',
                                            self.cfg.get('commission_bps', 2.0)),
                slip_stop_bps=self.cfg.get('cost_slip_stop_bps',
                                           self.cfg.get('slip_stop_bps', 8.0)),
            )

    def estimate_cost_R(self, df: pd.DataFrame, sl_mult=1.5,
                        session='london', rr=2.0) -> float:
        """ประมาณต้นทุนต่อ 1R (หน่วย R) จาก ATR ปัจจุบัน"""
        if not self.available or self.cost is None:
            return 0.0
        try:
            d = _ensure_atr(df)
            atr = float(d['ATR'].iloc[-1])
            price = float(d['close'].iloc[-1])
            if not np.isfinite(atr) or atr <= 0 or price <= 0:
                return 0.0
            stop_dist = sl_mult * atr
            if self.asset_type == 'forex':
                c_spread = self.cost.spread_price(session)
                c_comm = self.cost.commission_price(price)
                c_slip = self.cost.slip_stop_pips * self.cost.pip_size
            else:
                c_spread = self.cost.spread_price(price)
                c_comm = self.cost.commission_price(price)
                c_slip = self.cost.slip_stop_bps / 10000.0 * price
            total = c_spread + c_comm + c_slip
            return float(total / stop_dist) if stop_dist > 0 else 0.0
        except Exception:
            return 0.0

    def allow(self, df: pd.DataFrame, sl_mult=1.5, session='london',
              rr=2.0, n_events=1000, p_assumed=0.40,
              edge_assumed=None, verbose=False) -> tuple[bool, dict]:
        """คืน (ผ่านไหม, รายละเอียด)

        ตรรกะ (แก้จากเดิมที่กลับด้าน):
          - cost_R = ต้นทุนต่อ 1R  -> ต้องมี edge มากกว่านี้จึงจะกำไร
          - breakeven_wr = win rate ที่ทำให้ EV=0
          - ถ้า breakeven_wr สูงเกินกว่าที่ระบบทำได้จริง (p_assumed) -> veto
          - feasibility() ใช้เป็น "ข้อมูลพอไหม" (MDE) ไม่ใช่ตัวตัดสินต้นทุน
        """
        if not self.available:
            return True, {'reason': 'cost_model unavailable'}
        cost_R = self.estimate_cost_R(df, sl_mult, session, rr)
        be_wr = float(breakeven_winrate(rr, cost_R))
        info = {'cost_R': cost_R, 'rr': rr, 'breakeven_wr': be_wr,
                'p_assumed': p_assumed}

        # 1) ต้นทุนต้องไม่กิน edge ที่คาดไว้
        edge = edge_assumed if edge_assumed is not None else \
            CONFIG_EDGE_ASSUMED
        info['edge_assumed'] = edge
        if cost_R > edge:
            info['reason'] = (f'cost_R={cost_R:.4f} > edge ที่คาดไว้ {edge:.3f}R '
                              f'-> ต้นทุนกิน edge หมด')
            info['feasible'] = False
            return False, info

        # 2) breakeven win rate ต้องต่ำกว่าที่ระบบทำได้
        if be_wr > p_assumed:
            info['reason'] = (f'breakeven_wr={be_wr:.1%} > p_assumed={p_assumed:.1%} '
                              f'-> ต้องชนะเกินความสามารถ')
            info['feasible'] = False
            return False, info

        # 3) ข้อมูลพอไหม (MDE) — เตือนเท่านั้น ไม่ veto
        try:
            ok_data = feasibility(n_events, cost_R, rr=rr, p_assumed=p_assumed,
                                  verbose=verbose)
            info['data_sufficient'] = bool(ok_data)
        except Exception as e:
            info['data_sufficient'] = None
            info['feasibility_err'] = str(e)

        info['feasible'] = True
        info['reason'] = (f'ok (cost_R={cost_R:.4f} <= edge {edge:.3f}R, '
                          f'breakeven_wr={be_wr:.1%} <= {p_assumed:.1%})')
        return True, info


# ==================================================================
# 3) GLOBAL SCAN — คัดหุ้น/ดัชนี (ใช้กับ equity เท่านั้น)
# ==================================================================
class GlobalScanner:
    """ห่อ global_scan สำหรับใช้กับหุ้น/ดัชนีใน SYMBOLS_CONFIG"""

    def __init__(self, config: dict | None = None):
        self.cfg = config or {}
        self.available = GLOBAL_SCAN_AVAILABLE
        self.weights = self.cfg.get('weights', None)

    def signal_for(self, df: pd.DataFrame, use_gate=True) -> dict:
        """คืน dict แบบ engine อื่น"""
        if not self.available:
            return {'decision': 'HOLD', 'total_score': 0.0,
                    'confidence': 0.0, 'parts': {}, 'reason': 'global_scan unavailable'}
        try:
            d = df.copy()
            if 'adj_close' not in d.columns:
                d['adj_close'] = d['close']
            r = asset_signal(d, weights=self.weights, use_gate=use_gate)
            score = float(r.get('score', 0.0))
            conf = float(r.get('confidence', 0.0))
            sig = int(r.get('signal', 0))
            decision = 'BUY' if sig > 0 else 'SELL' if sig < 0 else 'HOLD'
            return {'decision': decision, 'total_score': score,
                    'confidence': conf, 'parts': r.get('parts', {}),
                    'reason': r.get('reason', '')}
        except Exception as e:
            return {'decision': 'HOLD', 'total_score': 0.0, 'confidence': 0.0,
                    'parts': {}, 'reason': f'global_scan err: {e}'}


# ==================================================================
# 4) DIAGNOSTICS — ตรวจ dead signal / redundancy (ใช้ตอน startup)
# ==================================================================
def diagnose_engines(panel: pd.DataFrame, weights: dict,
                     verbose=True) -> dict:
    """เรียก diagnose_signal_panel จาก de_core เพื่อดูว่า signal ตายหรือซ้ำ"""
    if not DE_CORE_AVAILABLE:
        return {}
    try:
        return diagnose_signal_panel(panel, weights, verbose=verbose)
    except Exception as e:
        if verbose:
            print(f"⚠️ diagnose_signal_panel error: {e}")
        return {}


def availability_report() -> dict:
    return {
        'de_core': DE_CORE_AVAILABLE,
        'cost_model': COST_MODEL_AVAILABLE,
        'global_scan': GLOBAL_SCAN_AVAILABLE,
    }
