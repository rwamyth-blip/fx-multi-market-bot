# Priors only - calibrate from backtest/null_calibration on YOUR data.
# direction: +1 bullish, -1 bearish, 0 neutral/context
_RAW = {
 "doji":(0.50,0),"dragonfly_doji":(0.55,1),"gravestone_doji":(0.55,-1),
 "long_legged_doji":(0.50,0),"spinning_top":(0.50,0),
 "hammer":(0.60,1),"inverted_hammer":(0.55,1),"hanging_man":(0.55,-1),
 "shooting_star":(0.58,-1),"marubozu_bull":(0.55,1),"marubozu_bear":(0.55,-1),
 "belt_hold_bull":(0.55,1),"belt_hold_bear":(0.55,-1),
 "bullish_engulfing":(0.63,1),"bearish_engulfing":(0.62,-1),
 "piercing":(0.60,1),"dark_cloud":(0.60,-1),
 "bullish_harami":(0.55,1),"bearish_harami":(0.55,-1),
 "tweezer_top":(0.55,-1),"tweezer_bottom":(0.55,1),
 "bullish_kicker":(0.65,1),"bearish_kicker":(0.65,-1),
 "counterattack_bull":(0.55,1),"counterattack_bear":(0.55,-1),
 "doji_star_bull":(0.58,1),"doji_star_bear":(0.58,-1),
 "morning_star":(0.65,1),"evening_star":(0.65,-1),
 "abandoned_baby_bull":(0.65,1),"abandoned_baby_bear":(0.65,-1),
 "three_white_soldiers":(0.62,1),"three_black_crows":(0.62,-1),
 "three_inside_up":(0.62,1),"three_inside_down":(0.62,-1),
 "three_outside_up":(0.62,1),"three_outside_down":(0.62,-1),
 "concealing_baby_swallow":(0.58,1),
 "rising_three":(0.60,1),"falling_three":(0.60,-1),
 "breakaway_bull":(0.60,1),"breakaway_bear":(0.60,-1),
}
PATTERN_DEFINITIONS = {k: {"reliability": v[0], "direction": v[1]} for k, v in _RAW.items()}
def score_pattern(name):
    return PATTERN_DEFINITIONS.get(name, {"reliability": 0.5})["reliability"] * 100
