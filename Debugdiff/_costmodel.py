from cost_model import FXCost, simulate_with_costs, cost_vs_stop_width, \
                       cost_report, feasibility

cost = FXCost(spread_by_session={'asia':1.8,'london':0.9,'overlap':0.8,
                                 'ny':1.1,'dead':3.5},
              commission_usd_rt=7.0, slip_stop_pips=0.8)

print(cost_vs_stop_width(df, cost, rr=2.0).to_string(index=False))

trades = simulate_with_costs(df, entries, cost, sl_mult=1.5, tp_mult=3.0,
                             session_col='Session')
stats_ = cost_report(trades, rr=2.0)
feasibility(len(trades), trades['cost_total'].mean())