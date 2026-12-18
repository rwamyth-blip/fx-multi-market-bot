"""
cost_model.py — ต้นทุนจริง + execution simulator
หัวใจ: cost_R = ต้นทุนรวม / (sl_mult x ATR)
       => ยิ่ง stop กว้าง ต้นทุนในหน่วย R ยิ่งเล็ก (มี trade-off กับ hit rate)
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from dataclasses import dataclass, field

EPS = 1e-12


# ==================================================================
# 1) MODEL
# ==================================================================
@dataclass
class FXCost:
    """ทุกค่าในหน่วย 'price' หรือ USD ต่อ 1 lot (100k)"""
    spread_by_session: dict = field(default_factory=lambda: {
        'asia': 1.8, 'london': 0.9, 'overlap': 0.8, 'ny': 1.1, 'dead': 3.5})
    pip_size: float = 0.0001
    commission_usd_rt: float = 7.0        # round turn ต่อ 1 lot
    contract_size: float = 100_000
    swap_long_pts: float = -0.8           # point ต่อ lot ต่อคืน
    swap_short_pts: float = 0.2
    triple_swap_weekday: int = 2          # พุธ = 2
    slip_entry_pips: float = 0.2
    slip_stop_pips: float = 0.8           # stop โดน slip มากกว่าเสมอ
    news_spread_mult: float = 6.0

    def spread_price(self, session, is_news=False):
        s = self.spread_by_session.get(session, 2.0) * self.pip_size
        return s * (self.news_spread_mult if is_news else 1.0)

    def commission_price(self, price):
        """แปลง USD/lot -> price units (ต่อ round turn)"""
        return self.commission_usd_rt / self.contract_size

    def swap_price(self, direction, nights, weekday_entry):
        pts = self.swap_long_pts if direction > 0 else self.swap_short_pts
        extra = 2 if (weekday_entry <= self.triple_swap_weekday <
                      weekday_entry + nights) else 0
        return pts * (nights + extra) * self.pip_size


@dataclass
class EquityCost:
    """หุ้น: ทุกอย่างเป็น bps ของ notional"""
    spread_bps: float = 5.0
    commission_bps: float = 2.0           # ต่อข้าง
    min_commission_usd: float = 1.0
    borrow_bps_annual: float = 50.0       # ค่ายืมสำหรับ short
    margin_bps_annual: float = 400.0
    impact_coef: float = 0.6              # square-root impact
    slip_stop_bps: float = 8.0

    def spread_price(self, price, **_):
        return price * self.spread_bps / 1e4

    def commission_price(self, price):
        return 2.0 * price * self.commission_bps / 1e4

    def impact_price(self, price, qty, adv):
        """Almgren square-root: impact ~ c * sigma * sqrt(Q/ADV)"""
        if adv <= 0 or qty <= 0:
            return 0.0
        return price * self.impact_coef * np.sqrt(qty / adv) / 100.0

    def financing_price(self, price, direction, nights):
        rate = self.borrow_bps_annual if direction < 0 else self.margin_bps_annual
        return price * rate / 1e4 * nights / 252.0


# ==================================================================
# 2) EXECUTION SIMULATOR — triple barrier ที่รู้จักต้นทุนจริง
# ==================================================================
def simulate_with_costs(df, entries, cost, sl_mult=1.5, tp_mult=3.0,
                        horizon=24, atr_col='ATR', session_col=None,
                        news_col=None, qty=1.0, adv=None, gmt_offset=0):
    """
    entries : array -1/0/+1 ต่อแท่ง
    คืน DataFrame ต่อไม้ พร้อม R_gross / R_net / breakdown ต้นทุน
    """
    o = df['open'].to_numpy(float); h = df['high'].to_numpy(float)
    l = df['low'].to_numpy(float);  c = df['close'].to_numpy(float)
    a = df[atr_col].to_numpy(float); n = len(c)
    idx = df.index
    sess = df[session_col].to_numpy() if session_col else np.array(['london'] * n)
    news = df[news_col].to_numpy(bool) if news_col else np.zeros(n, bool)
    is_fx = isinstance(cost, FXCost)

    rows = []
    busy = -1
    for i in np.where(np.asarray(entries) != 0)[0]:
        if i <= busy or i + horizon + 1 >= n or not (a[i] > 0):
            continue
        d = int(np.sign(entries[i]))
        ref = c[i]
        risk = sl_mult * a[i]

        # ---- ต้นทุนเข้า ----
        spr = cost.spread_price(sess[i], news[i]) if is_fx \
              else cost.spread_price(ref)
        slip_in = (cost.slip_entry_pips * cost.pip_size) if is_fx else \
                  cost.impact_price(ref, qty, adv or 1e9)
        entry = ref + d * (spr / 2.0 + slip_in)

        tp = entry + d * tp_mult * a[i]
        sl = entry - d * risk

        # ---- เดินไปข้างหน้า ----
        exit_px, exit_i, reason = None, None, None
        for j in range(i + 1, i + 1 + horizon):
            gap_hit = (o[j] <= sl) if d > 0 else (o[j] >= sl)
            if gap_hit:
                exit_px, exit_i, reason = o[j], j, 'gap_stop'; break
            if (l[j] <= sl) if d > 0 else (h[j] >= sl):
                slip_sl = (cost.slip_stop_pips * cost.pip_size) if is_fx \
                          else ref * cost.slip_stop_bps / 1e4
                exit_px, exit_i, reason = sl - d * slip_sl, j, 'stop'; break
            if (h[j] >= tp) if d > 0 else (l[j] <= tp):
                exit_px, exit_i, reason = tp, j, 'target'; break
        if exit_px is None:
            exit_px, exit_i, reason = c[i + horizon], i + horizon, 'timeout'

        # ---- ต้นทุนออก ----
        spr_out = cost.spread_price(sess[exit_i], news[exit_i]) if is_fx \
                  else cost.spread_price(ref)
        exit_fill = exit_px - d * spr_out / 2.0

        comm = cost.commission_price(ref) if is_fx else cost.commission_price(ref)
        nights = max(0, (idx[exit_i].normalize() - idx[i].normalize()).days)
        fin = cost.swap_price(d, nights, idx[i].weekday()) if is_fx \
              else -cost.financing_price(ref, d, nights)

        gross = d * (exit_px - ref) / risk
        net = (d * (exit_fill - entry) - comm + fin) / risk

        rows.append(dict(
            i=i, time=idx[i], dir=d, bars=exit_i - i, nights=nights,
            reason=reason, R_gross=gross, R_net=net,
            c_spread=(spr / 2 + spr_out / 2) / risk,
            c_slip=(slip_in + (cost.slip_stop_pips*cost.pip_size if
                    (is_fx and reason == 'stop') else 0.0)) / risk,
            c_comm=comm / risk, c_fin=-fin / risk,
            cost_total=gross - net, session=sess[i]))
        busy = exit_i

    return pd.DataFrame(rows)


# ==================================================================
# 3) BREAKEVEN & SENSITIVITY
# ==================================================================
def breakeven_winrate(rr, cost_R):
    """EV = p*rr - (1-p) - cost_R = 0"""
    return (1.0 + cost_R) / (1.0 + rr)


def cost_vs_stop_width(df, cost, sl_range=(0.5, 4.0), n=14, rr=2.0,
                       session='london', atr_col='ATR'):
    """
    ต้นทุนในหน่วย R ลดลงเมื่อ stop กว้างขึ้น -> ตารางช่วยเลือก sl_mult
    """
    atr = float(np.nanmedian(df[atr_col]))
    price = float(df['close'].median())
    is_fx = isinstance(cost, FXCost)
    spr = cost.spread_price(session) if is_fx else cost.spread_price(price)
    slip = (cost.slip_entry_pips + cost.slip_stop_pips) * cost.pip_size if is_fx \
           else price * cost.slip_stop_bps / 1e4
    comm = cost.commission_price(price)

    rows = []
    for s in np.linspace(*sl_range, n):
        risk = s * atr
        cR = (spr + slip + comm) / risk
        rows.append(dict(sl_atr=round(s, 2), risk_price=round(risk, 6),
                         cost_R=round(cR, 4),
                         breakeven_win=round(breakeven_winrate(rr, cR), 4),
                         edge_needed=round(cR, 4)))
    return pd.DataFrame(rows)


def cost_report(trades, rr=2.0):
    if trades.empty:
        print("ไม่มีไม้"); return {}
    g, nt = trades['R_gross'], trades['R_net']
    parts = ['c_spread', 'c_slip', 'c_comm', 'c_fin']
    print("\n" + "="*72)
    print("COST-ADJUSTED PERFORMANCE")
    print("="*72)
    print(f"  จำนวนไม้           : {len(trades)}")
    print(f"  avg R (gross)      : {g.mean():+.4f}")
    print(f"  avg R (net)        : {nt.mean():+.4f}")
    print(f"  ต้นทุนเฉลี่ย/ไม้    : {trades['cost_total'].mean():.4f} R")
    print(f"  edge ที่หายไป      : {100*(1-nt.mean()/g.mean()) if abs(g.mean())>EPS else 0:.1f}%")
    print(f"  win (gross/net)    : {(g>0).mean():.1%} / {(nt>0).mean():.1%}")
    print("\n  แยกต้นทุน (หน่วย R):")
    for p in parts:
        print(f"    {p:<10} {trades[p].mean():.4f}  "
              f"({100*trades[p].mean()/max(trades['cost_total'].mean(),EPS):5.1f}%)")
    print(f"\n  breakeven win rate ที่ต้องได้ : "
          f"{breakeven_winrate(rr, trades['cost_total'].mean()):.1%}")
    print("\n  ต้นทุนตาม session:")
    print(trades.groupby('session')['cost_total'].agg(['mean','count'])
          .to_string())
    verdict = "รอด" if nt.mean() > 0 else "ไม่รอดต้นทุน"
    print(f"\n  ==> {verdict}")
    return dict(n=len(trades), avg_gross=g.mean(), avg_net=nt.mean(),
                survives=bool(nt.mean() > 0))


# ==================================================================
# 4) รวม MDE + cost -> go/no-go
# ==================================================================
def feasibility(n_events, cost_R, rr=2.0, p_assumed=0.40,
                alpha=0.05, power=0.80, verbose=True):
    from scipy import stats
    z = stats.norm.ppf(1 - alpha/2) + stats.norm.ppf(power)
    mu = p_assumed*rr - (1-p_assumed)
    sd = np.sqrt(p_assumed*(rr-mu)**2 + (1-p_assumed)*(-1-mu)**2)
    mde = z*sd/np.sqrt(max(n_events, 1))
    if verbose:
        print("\n" + "="*72)
        print("FEASIBILITY — เอา MDE มาชนกับ cost")
        print("="*72)
        print(f"  N events              : {n_events:,}")
        print(f"  MDE (เล็กสุดที่เห็นได้) : {mde:.4f} R")
        print(f"  cost (เล็กสุดที่คุ้ม)   : {cost_R:.4f} R")
    if mde > cost_R * 3:
        if verbose:
            print(f"\n  ==> ข้อมูลไม่พอ: ต้องมี edge >= {mde:.3f}R ถึงจะ 'เห็น'")
            print(f"      แต่ edge ขนาดนั้นใหญ่ผิดปกติ -> ถ้าเจอ ให้สงสัย look-ahead")
            print(f"      N ที่ควรมี: {int((z*sd/(cost_R*2))**2):,} events")
        return False
    if verbose:
        print(f"\n  ==> ขนาดข้อมูลใช้ได้ : เห็น edge ที่ระดับ ~{cost_R*2:.3f}R ได้")
    return True