"""
candlestick_scanner_improved.py
- รองรับ point parameter (ลด false positive ในช่วง ranging)
- เพิ่มฟังก์ชัน score_pattern และ scan_with_score
- ปรับปรุงเงื่อนไข Doji, Engulfing, Hammer ให้แม่นยำขึ้น
- ตรวจจับ Candlestick Patterns ครบถ้วนตามตำรา Japanese Candlestick Charting
"""

import pandas as pd
import numpy as np

# ------------------------------------------------------------
# PATTERN_DEFINITIONS (ครบถ้วน)
# ------------------------------------------------------------
PATTERN_DEFINITIONS = {
    # BEARISH REVERSAL
    'Abandon_Baby_Bearish': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'High'},
    'Advanced_Block': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Belt_Hold_Bearish': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'Low'},
    'Dark_Cloud_Cover': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'High'},
    'Deliberation': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Doji_Star_Bearish': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Engulfing_Bearish': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Evening_Doji_Star': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'High'},
    'Evening_Star': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'High'},
    'Gravestone_Doji_Bearish': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'Low/Moderate'},
    'Gravestone_Doji_Bullish': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'Low'},
    'Hanging_Man': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'Low/Moderate'},
    'Harami_Bearish': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'Low'},
    'Harami_Cross_Bearish': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Identical_Three_Crows': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'High'},
    'Kicking_Bearish': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'High'},
    'Meeting_Lines_Bearish': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Shooting_Star': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'Low/Moderate'},
    'Three_Black_Crows': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'High'},
    'Three_Inside_Down': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'High'},
    'Three_Outside_Down': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'High'},
    'Tri_Star_Bearish': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Two_Crows': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Upside_Gap_Two_Crows': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'High'},
    # BEARISH CONTINUATION
    'Downside_Gap_Three_Methods': {'trend': 'Bearish', 'type': 'Continuation', 'reliability': 'Moderate'},
    'Downside_Tasuki_Gap': {'trend': 'Bearish', 'type': 'Continuation', 'reliability': 'Moderate'},
    'Falling_Three_Methods': {'trend': 'Bearish', 'type': 'Continuation', 'reliability': 'High'},
    'In_Neck': {'trend': 'Bearish', 'type': 'Continuation', 'reliability': 'Moderate'},
    'On_Neck': {'trend': 'Bearish', 'type': 'Continuation', 'reliability': 'Moderate'},
    'Separating_Lines_Bearish': {'trend': 'Bearish', 'type': 'Continuation', 'reliability': 'Low'},
    'Side_By_Side_White_Lines_Bearish': {'trend': 'Bearish', 'type': 'Continuation', 'reliability': 'Moderate'},
    'Thrusting': {'trend': 'Bearish', 'type': 'Continuation', 'reliability': 'Low'},
    # BULLISH REVERSAL
    'Abandon_Baby_Bullish': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'High'},
    'Belt_Hold_Bullish': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'Low'},
    'Breakaway_Bullish': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Breakaway_Bearish': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Concealing_Baby_Swallow': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'High'},
    'Doji_Star_Bullish': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Dragonfly_Doji_Bullish': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'Low/Moderate'},
    'Dragonfly_Doji_Bearish': {'trend': 'Bearish', 'type': 'Reversal', 'reliability': 'Low'},
    'Engulfing_Bullish': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Hammer': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'Low/Moderate'},
    'Harami_Bullish': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'High'},
    'Harami_Cross_Bullish': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'High'},
    'Homing_Pigeon': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Inverted_Hammer': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'Low/Moderate'},
    'Kicking_Bullish': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'High'},
    'Ladder_Bottom': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Mat_Hold': {'trend': 'Bullish', 'type': 'Continuation', 'reliability': 'High'},
    'Matching_Low': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'High'},
    'Meeting_Lines_Bullish': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Morning_Doji_Star': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'High'},
    'Morning_Star': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'High'},
    'Piercing_Line': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Rising_Three_Methods': {'trend': 'Bullish', 'type': 'Continuation', 'reliability': 'High'},
    'Separating_Lines_Bullish': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'Low'},
    'Side_by_Side_White_Lines': {'trend': 'Bullish', 'type': 'Continuation', 'reliability': 'High'},
    'Stick_Sandwich': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Three_Inside_Up': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'High'},
    'Three_Outside_Up': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'High'},
    'Three_Stars_in_the_South': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Three_White_Soldiers': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'High'},
    'Tri_Star_Bullish': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Unique_Three_River_Bottom': {'trend': 'Bullish', 'type': 'Reversal', 'reliability': 'Moderate'},
    'Upside_Gap_Three_Methods': {'trend': 'Bullish', 'type': 'Continuation', 'reliability': 'Moderate'},
    # BULLISH CONTINUATION
    'Three_Line_Strike_Bullish': {'trend': 'Bullish', 'type': 'Continuation', 'reliability': 'Low'},
    'Three_Line_Strike_Bearish': {'trend': 'Bearish', 'type': 'Continuation', 'reliability': 'Low'},
    'Upside_Tasuki_Gap': {'trend': 'Bullish', 'type': 'Continuation', 'reliability': 'Moderate'},
}

# ------------------------------------------------------------
# Helper functions (เพิ่ม point parameter)
# ------------------------------------------------------------
def _add_candle_features(df, point=0.0001, atr_n=14):
    # FIX #6: ทุกอัตราส่วนหารด้วย (Range + eps) — แท่ง High==Low ต้องไม่เกิด inf/NaN
    # + เพิ่มคอลัมน์ BodyRatio/USR/LSR/ATR/Body_Significant สำหรับ threshold ตาม volatility
    df = df.copy()
    eps = 1e-9
    df['Range'] = df['High'] - df['Low']
    df['Body'] = (df['Close'] - df['Open']).abs()
    df['Upper_Shadow'] = df['High'] - df[['Open', 'Close']].max(axis=1)
    df['Lower_Shadow'] = df[['Open', 'Close']].min(axis=1) - df['Low']

    rng = df['Range'] + eps
    df['BodyRatio'] = df['Body'] / rng
    df['USR'] = df['Upper_Shadow'] / rng
    df['LSR'] = df['Lower_Shadow'] / rng

    # ATR สำหรับ normalize threshold
    tr = pd.concat([
        df['High'] - df['Low'],
        (df['High'] - df['Close'].shift(1)).abs(),
        (df['Low'] - df['Close'].shift(1)).abs()
    ], axis=1).max(axis=1)
    df['ATR'] = tr.rolling(atr_n, min_periods=1).mean()

    df['Is_Doji'] = (df['BodyRatio'] < 0.10) & (df['Range'] > point * 10)
    df['Is_Bullish'] = df['Close'] > df['Open']
    df['Is_Bearish'] = df['Close'] < df['Open']
    df['Is_Marubozu'] = (df['USR'] < 0.10) & (df['LSR'] < 0.10) & (df['BodyRatio'] > 0.80)

    # FIX #6: ใช้ ratio ทั้งหมด ไม่หารด้วย Body ที่อาจเป็น 0
    df['Is_Hammer_Like'] = (df['LSR'] > 0.60) & (df['USR'] < 0.15) & (df['BodyRatio'] < 0.35)
    df['Is_ShootingStar_Like'] = (df['USR'] > 0.60) & (df['LSR'] < 0.15) & (df['BodyRatio'] < 0.35)

    # body มีนัยสำคัญเทียบ volatility (แทน point*20 ที่พังเมื่อ vol เปลี่ยน)
    df['Body_Significant'] = df['Body'] >= df['ATR'] * 0.45
    return df

def _detect_engulfing(df, point=0.0001):
    # FIX (bonus): ใช้ ATR แทน point*20 คงที่ (พังเมื่อ volatility เปลี่ยน)
    prev_body = (df['Close'].shift(1) - df['Open'].shift(1)).abs()
    sig = prev_body >= df['ATR'].shift(1) * 0.30
    df['Engulfing_Bullish'] = (
        df['Is_Bearish'].shift(1) & df['Is_Bullish'] & sig &
        (df['Close'] > df['Open'].shift(1)) & (df['Open'] < df['Close'].shift(1)) &
        df['Body_Significant']
    )
    df['Engulfing_Bearish'] = (
        df['Is_Bullish'].shift(1) & df['Is_Bearish'] & sig &
        (df['Close'] < df['Open'].shift(1)) & (df['Open'] > df['Close'].shift(1)) &
        df['Body_Significant']
    )
    return df

def _detect_doji_star(df, point=0.0001):
    df['Doji_Star_Bullish'] = df['Is_Doji'] & (df['Low'] > df['High'].shift(1) + point * 10)
    df['Doji_Star_Bearish'] = df['Is_Doji'] & (df['High'] < df['Low'].shift(1) - point * 10)
    return df

def _detect_abandoned_baby(df):
    df['Abandon_Baby_Bullish'] = (
        df['Is_Bearish'].shift(2) & df['Is_Doji'].shift(1) & df['Is_Bullish'] &
        (df['Low'].shift(1) > df['High'].shift(2)) & (df['Low'] > df['High'].shift(1))
    )
    df['Abandon_Baby_Bearish'] = (
        df['Is_Bullish'].shift(2) & df['Is_Doji'].shift(1) & df['Is_Bearish'] &
        (df['High'].shift(1) < df['Low'].shift(2)) & (df['High'] < df['Low'].shift(1))
    )
    return df

def _detect_advance_block(df):
    df['Advanced_Block'] = (
        df['Is_Bullish'].shift(2) & df['Is_Bullish'].shift(1) & df['Is_Bullish'] &
        (df['Upper_Shadow'] > df['Body']) & (df['Body'] < df['Body'].shift(1)) &
        (df['Close'] < df['High'].shift(1))
    )
    return df

def _detect_belt_hold(df, point=0.0001):
    # FIX: tolerance = max(point*2, ATR*0.02) + BodyRatio แทนสูตร Range*0.7 (point คงที่พังเมื่อ vol เปลี่ยน)
    tol = np.maximum(point * 2, df['ATR'] * 0.02)
    df['Belt_Hold_Bullish'] = (
        df['Is_Bullish'] & ((df['Open'] - df['Low']).abs() <= tol) &
        (df['BodyRatio'] > 0.70) & df['Body_Significant']
    )
    df['Belt_Hold_Bearish'] = (
        df['Is_Bearish'] & ((df['Open'] - df['High']).abs() <= tol) &
        (df['BodyRatio'] > 0.70) & df['Body_Significant']
    )
    return df

def _detect_breakaway(df):
    if len(df) < 5:
        df['Breakaway_Bullish'] = False
        df['Breakaway_Bearish'] = False
        return df
    df['Breakaway_Bullish'] = (
        df['Is_Bearish'].shift(4) & df['Is_Bearish'].shift(3) & df['Is_Bearish'].shift(2) &
        df['Is_Bullish'].shift(1) & df['Is_Bullish'] &
        (df['Open'] > df['High'].shift(1)) & (df['Low'] > df['Low'].shift(4))
    )
    df['Breakaway_Bearish'] = (
        df['Is_Bullish'].shift(4) & df['Is_Bullish'].shift(3) & df['Is_Bullish'].shift(2) &
        df['Is_Bearish'].shift(1) & df['Is_Bearish'] &
        (df['Open'] < df['Low'].shift(1)) & (df['High'] < df['High'].shift(4))
    )
    return df

def _detect_concealing_baby_swallow(df):
    if len(df) < 4:
        df['Concealing_Baby_Swallow'] = False
        return df
    df['Concealing_Baby_Swallow'] = (
        df['Is_Bearish'].shift(3) & df['Is_Bearish'].shift(2) & df['Is_Doji'].shift(1) &
        df['Is_Bullish'] & (df['Close'] > df['Open'].shift(1)) & (df['Open'] < df['Close'].shift(1))
    )
    return df

def _detect_dark_cloud_cover(df):
    mid_prev = (df['Open'].shift(1) + df['Close'].shift(1)) / 2
    df['Dark_Cloud_Cover'] = (
        df['Is_Bullish'].shift(1) & df['Is_Bearish'] &
        (df['Open'] > df['High'].shift(1)) & (df['Close'] < mid_prev) & (df['Close'] > df['Open'].shift(1))
    )
    return df

def _detect_deliberation(df):
    # FIX: เงื่อนไขเดิม (แท่งกลาง bullish AND doji พร้อมกัน) แทบเป็นไปไม่ได้ -> dead code
    # ตำรา: ขาวยาว 2 แท่งไต่ขึ้น ตามด้วยแท่งขาวตัวเล็กเปิดเท่า/สูงกว่าปิดก่อนหน้า
    df['Deliberation'] = (
        df['Is_Bullish'].shift(2) & df['Is_Bullish'].shift(1) & df['Is_Bullish'] &
        (df['Close'].shift(1) > df['Close'].shift(2)) &
        (df['BodyRatio'].shift(2) > 0.50) & (df['BodyRatio'].shift(1) > 0.50) &
        (df['BodyRatio'] < 0.35) & (df['Open'] >= df['Close'].shift(1))
    )
    return df

def _detect_dragonfly_gravestone_doji(df):
    # FIX: pure ratio ต่อ Range — เดิม (1) Upper<Body เป็นไปไม่ได้เมื่อ Body≈0
    # (2) Lower>3*Body พังเมื่อ Body=0 เป๊ะ (0>0=False) — เจอจาก test suite
    df['Dragonfly_Doji'] = df['Is_Doji'] & (df['Lower_Shadow'] / (df['Range'] + 1e-9) > 0.66) & (df['Upper_Shadow'] / (df['Range'] + 1e-9) < 0.1)
    df['Gravestone_Doji'] = df['Is_Doji'] & (df['Upper_Shadow'] / (df['Range'] + 1e-9) > 0.66) & (df['Lower_Shadow'] / (df['Range'] + 1e-9) < 0.1)
    df['Dragonfly_Doji_Bullish'] = df['Dragonfly_Doji'] & (df['Close'] > df['Open'])
    df['Dragonfly_Doji_Bearish'] = df['Dragonfly_Doji'] & (df['Close'] < df['Open'])
    df['Gravestone_Doji_Bullish'] = df['Gravestone_Doji'] & (df['Close'] > df['Open'])
    df['Gravestone_Doji_Bearish'] = df['Gravestone_Doji'] & (df['Close'] < df['Open'])
    return df

def _detect_downside_gap_methods(df):
    if len(df) < 4:
        df['Downside_Gap_Three_Methods'] = False
        return df
    df['Downside_Gap_Three_Methods'] = (
        df['Is_Bearish'].shift(3) & df['Is_Bearish'].shift(2) &
        (df['High'].shift(2) < df['Low'].shift(3)) &
        df['Is_Bullish'].shift(1) & df['Is_Bearish'] & (df['High'] < df['High'].shift(2))
    )
    return df

def _detect_downside_tasuki_gap(df):
    df['Downside_Tasuki_Gap'] = (
        df['Is_Bearish'].shift(2) & df['Is_Bearish'].shift(1) & df['Is_Bullish'] &
        (df['High'].shift(1) < df['Low'].shift(2)) & (df['Open'] < df['Close'].shift(1)) &
        (df['Close'] > df['Open'].shift(2))
    )
    return df

def _detect_evening_doji_star(df):
    df['Evening_Doji_Star'] = (
        df['Is_Bullish'].shift(2) & df['Is_Doji'].shift(1) & df['Is_Bearish'] &
        (df['Low'].shift(1) > df['High'].shift(2)) &
        (df['Close'] < (df['Open'].shift(2) + df['Close'].shift(2)) / 2)
    )
    return df

def _detect_evening_star(df):
    small_body = (df['Body'].shift(1) / (df['Range'].shift(1) + 1e-9)) < 0.3
    df['Evening_Star'] = (
        df['Is_Bullish'].shift(2) & small_body & df['Is_Bearish'] &
        (df['Open'] < df['Close'].shift(1)) &
        (df['Close'] < (df['Open'].shift(2) + df['Close'].shift(2)) / 2)
    )
    return df

def _detect_falling_three_methods(df):
    if len(df) < 5:
        df['Falling_Three_Methods'] = False
        return df
    inside_range = (
        (df['High'].shift(3) < df['High'].shift(4)) & (df['Low'].shift(3) > df['Low'].shift(4)) &
        (df['High'].shift(2) < df['High'].shift(4)) & (df['Low'].shift(2) > df['Low'].shift(4)) &
        (df['High'].shift(1) < df['High'].shift(4)) & (df['Low'].shift(1) > df['Low'].shift(4))
    )
    df['Falling_Three_Methods'] = (
        df['Is_Bearish'].shift(4) &
        df['Is_Bullish'].shift(3) & df['Is_Bullish'].shift(2) & df['Is_Bullish'].shift(1) &
        inside_range & df['Is_Bearish'] & (df['Close'] < df['Close'].shift(4))
    )
    return df

def _detect_hammer_hanging_man(df):
    df['Hammer'] = df['Is_Hammer_Like'] & (df['Close'] > df['Open'])
    df['Hanging_Man'] = df['Is_Hammer_Like'] & (df['Close'] < df['Open'])
    return df

def _detect_harami(df):
    # FIX #1: ฝั่ง Bearish กลับด้าน — แท่งก่อนหน้า "ขาว" -> ขอบ = Close.shift(1)/Open.shift(1)
    # โค้ดเดิมใช้ High < Open.shift(1) & Low > Close.shift(1) ทั้งสองฝั่ง = ตรวจไม่เจอเลย
    body_prev = (df['Close'].shift(1) - df['Open'].shift(1)).abs()
    small = df['Body'] < body_prev * 0.60
    # prev = ดำ : top=Open.shift(1), bottom=Close.shift(1)
    df['Harami_Bullish'] = (
        df['Is_Bearish'].shift(1) & df['Is_Bullish'] & small &
        (df['High'] < df['Open'].shift(1)) & (df['Low'] > df['Close'].shift(1))
    )
    # prev = ขาว : top=Close.shift(1), bottom=Open.shift(1)   <-- FIX
    df['Harami_Bearish'] = (
        df['Is_Bullish'].shift(1) & df['Is_Bearish'] & small &
        (df['High'] < df['Close'].shift(1)) & (df['Low'] > df['Open'].shift(1))
    )
    return df

def _detect_harami_cross(df):
    # FIX #2: ฝั่ง Bearish กลับด้านขอบเช่นกัน
    df['Harami_Cross_Bullish'] = (
        df['Is_Bearish'].shift(1) & df['Is_Doji'] &
        (df['High'] < df['Open'].shift(1)) & (df['Low'] > df['Close'].shift(1))
    )
    df['Harami_Cross_Bearish'] = (                                    # <-- FIX
        df['Is_Bullish'].shift(1) & df['Is_Doji'] &
        (df['High'] < df['Close'].shift(1)) & (df['Low'] > df['Open'].shift(1))
    )
    return df

def _detect_homing_pigeon(df):
    df['Homing_Pigeon'] = (
        df['Is_Bearish'].shift(1) & df['Is_Bearish'] &
        (df['Open'] > df['Open'].shift(1)) & (df['Close'] < df['Close'].shift(1)) &
        (df['Close'] > df['Open'].shift(1))
    )
    return df

def _detect_identical_three_crows(df):
    df['Identical_Three_Crows'] = (
        df['Is_Bearish'] & df['Is_Bearish'].shift(1) & df['Is_Bearish'].shift(2) &
        (abs(df['Close'] - df['Close'].shift(1)) / (df['Close'] + 1e-9) < 0.01) &
        (abs(df['Close'].shift(1) - df['Close'].shift(2)) / (df['Close'].shift(1) + 1e-9) < 0.01)
    )
    return df

def _detect_in_on_neck_thrusting(df, point=0.0001):
    # FIX #4: ตำรา = แท่งดำยาว -> แท่งขาว gap ลง แล้วปิดไม่ถึงกึ่งกลางแท่งดำ
    # ระดับเจาะเรียงกันและ mutually exclusive:
    #   On-Neck (ปิด ≈ ปิดแท่งดำ) < In-Neck (เจาะนิดเดียว) < Thrusting (ลึกแต่ไม่ถึงกลาง)
    #   เกินกึ่งกลาง = Piercing Line (กลับตัว) ไม่ใช่กลุ่มนี้
    prev_bear = df['Is_Bearish'].shift(1)
    gap_down = df['Open'] < df['Low'].shift(1)
    mid_prev = (df['Open'].shift(1) + df['Close'].shift(1)) / 2.0
    tol = np.maximum(point * 2, df['ATR'] * 0.03)
    df['On_Neck'] = (
        prev_bear & df['Is_Bullish'] & gap_down &
        ((df['Close'] - df['Close'].shift(1)).abs() <= tol)
    )
    df['In_Neck'] = (
        prev_bear & df['Is_Bullish'] & gap_down &
        (df['Close'] > df['Close'].shift(1)) &
        (df['Close'] <= df['Close'].shift(1) + df['Body'].shift(1) * 0.15)
    )
    df['Thrusting'] = (
        prev_bear & df['Is_Bullish'] & gap_down &
        (df['Close'] > df['Close'].shift(1) + df['Body'].shift(1) * 0.15) &
        (df['Close'] < mid_prev)
    )
    return df

def _detect_inverted_hammer(df):
    df['Inverted_Hammer'] = df['Is_ShootingStar_Like'] & (df['Close'] > df['Open'])
    return df

def _detect_kicking(df):
    df['Kicking_Bullish'] = (
        df['Is_Marubozu'].shift(1) & df['Is_Bearish'].shift(1) &
        df['Is_Marubozu'] & df['Is_Bullish'] & (df['Low'] > df['High'].shift(1))
    )
    df['Kicking_Bearish'] = (
        df['Is_Marubozu'].shift(1) & df['Is_Bullish'].shift(1) &
        df['Is_Marubozu'] & df['Is_Bearish'] & (df['High'] < df['Low'].shift(1))
    )
    return df

def _detect_ladder_bottom(df):
    if len(df) < 5:
        df['Ladder_Bottom'] = False
        return df
    df['Ladder_Bottom'] = (
        df['Is_Bearish'].shift(4) & df['Is_Bearish'].shift(3) & df['Is_Bearish'].shift(2) &
        df['Is_Bearish'].shift(1) & df['Is_Bullish'] &
        (df['Low'].shift(2) > df['Low'].shift(3)) & (df['Close'] > df['Open'].shift(4))
    )
    return df

def _detect_mat_hold(df):
    if len(df) < 5:
        df['Mat_Hold'] = False
        return df
    inside_range = (
        (df['Low'].shift(3) > df['Low'].shift(4)) & (df['High'].shift(3) < df['High'].shift(4)) &
        (df['Low'].shift(2) > df['Low'].shift(4)) & (df['High'].shift(2) < df['High'].shift(4)) &
        (df['Low'].shift(1) > df['Low'].shift(4)) & (df['High'].shift(1) < df['High'].shift(4))
    )
    df['Mat_Hold'] = (
        df['Is_Bullish'].shift(4) &
        df['Is_Bearish'].shift(3) & df['Is_Bearish'].shift(2) & df['Is_Bearish'].shift(1) &
        inside_range & df['Is_Bullish'] & (df['Close'] > df['Close'].shift(4))
    )
    return df

def _detect_matching_low(df):
    # FIX #7: Matching Low นิยามที่ "Close เท่ากัน" (ไม่ใช่ Low) + แท่งแรกต้องมี body มีนัยสำคัญ
    rel = (df['Close'] - df['Close'].shift(1)).abs() / (df['Close'].shift(1) + 1e-9)
    sig = df['Body'].shift(1) / (df['Close'].shift(1) + 1e-9) > 0.005
    df['Matching_Low'] = (
        df['Is_Bearish'].shift(1) & df['Is_Bearish'] & (rel < 0.01) & sig
    )
    return df

def _detect_meeting_lines(df):
    df['Meeting_Lines_Bullish'] = (
        df['Is_Bearish'].shift(1) & df['Is_Bullish'] &
        (abs(df['Close'] - df['Close'].shift(1)) / (df['Close'] + 1e-9) < 0.01)
    )
    df['Meeting_Lines_Bearish'] = (
        df['Is_Bullish'].shift(1) & df['Is_Bearish'] &
        (abs(df['Close'] - df['Close'].shift(1)) / (df['Close'] + 1e-9) < 0.01)
    )
    return df

def _detect_morning_doji_star(df):
    df['Morning_Doji_Star'] = (
        df['Is_Bearish'].shift(2) & df['Is_Doji'].shift(1) & df['Is_Bullish'] &
        (df['High'].shift(1) < df['Low'].shift(2)) &
        (df['Close'] > (df['Open'].shift(2) + df['Close'].shift(2)) / 2)
    )
    return df

def _detect_morning_star(df):
    small_body = (df['Body'].shift(1) / (df['Range'].shift(1) + 1e-9)) < 0.3
    df['Morning_Star'] = (
        df['Is_Bearish'].shift(2) & small_body & df['Is_Bullish'] &
        (df['Open'] > df['Close'].shift(1)) &
        (df['Close'] > (df['Open'].shift(2) + df['Close'].shift(2)) / 2)
    )
    return df

def _detect_piercing_line(df):
    mid_prev = (df['Open'].shift(1) + df['Close'].shift(1)) / 2
    df['Piercing_Line'] = (
        df['Is_Bearish'].shift(1) & df['Is_Bullish'] &
        (df['Open'] < df['Low'].shift(1)) & (df['Close'] > mid_prev) & (df['Close'] < df['Open'].shift(1))
    )
    return df

def _detect_rising_three_methods(df):
    if len(df) < 5:
        df['Rising_Three_Methods'] = False
        return df
    inside_range = (
        (df['High'].shift(3) < df['High'].shift(4)) & (df['Low'].shift(3) > df['Low'].shift(4)) &
        (df['High'].shift(2) < df['High'].shift(4)) & (df['Low'].shift(2) > df['Low'].shift(4)) &
        (df['High'].shift(1) < df['High'].shift(4)) & (df['Low'].shift(1) > df['Low'].shift(4))
    )
    df['Rising_Three_Methods'] = (
        df['Is_Bullish'].shift(4) &
        df['Is_Bearish'].shift(3) & df['Is_Bearish'].shift(2) & df['Is_Bearish'].shift(1) &
        inside_range & df['Is_Bullish'] & (df['Close'] > df['Close'].shift(4))
    )
    return df

def _detect_separating_lines(df):
    df['Separating_Lines_Bullish'] = (
        df['Is_Bearish'].shift(1) & df['Is_Bullish'] &
        (abs(df['Open'] - df['Open'].shift(1)) / (df['Open'] + 1e-9) < 0.01)
    )
    df['Separating_Lines_Bearish'] = (
        df['Is_Bullish'].shift(1) & df['Is_Bearish'] &
        (abs(df['Open'] - df['Open'].shift(1)) / (df['Open'] + 1e-9) < 0.01)
    )
    return df

def _detect_shooting_star(df):
    df['Shooting_Star'] = df['Is_ShootingStar_Like'] & (df['Close'] < df['Open'])
    return df

def _detect_side_by_side_white(df):
    body_ratio = (df['Body'] / (df['Body'].shift(1) + 1e-9))
    df['Side_by_Side_White_Lines'] = (
        df['Is_Bullish'].shift(1) & df['Is_Bullish'] &
        (abs(df['Close'] - df['Close'].shift(1)) / (df['Close'].shift(1) + 1e-9) < 0.01) &
        (body_ratio > 0.8) & (body_ratio < 1.2)
    )
    df['Side_By_Side_White_Lines_Bearish'] = (
        df['Is_Bearish'].shift(1) & df['Is_Bearish'] &
        (abs(df['Close'] - df['Close'].shift(1)) / (df['Close'].shift(1) + 1e-9) < 0.01) &
        (body_ratio > 0.8) & (body_ratio < 1.2)
    )
    return df

def _detect_stick_sandwich(df):
    df['Stick_Sandwich'] = (
        df['Is_Bearish'].shift(2) & df['Is_Bullish'].shift(1) & df['Is_Bearish'] &
        (abs(df['Close'] - df['Close'].shift(2)) / (df['Close'] + 1e-9) < 0.01)
    )
    return df

def _detect_three_black_crows(df):
    df['Three_Black_Crows'] = (
        df['Is_Bearish'] & df['Is_Bearish'].shift(1) & df['Is_Bearish'].shift(2) &
        (df['Close'] < df['Close'].shift(1)) & (df['Close'].shift(1) < df['Close'].shift(2)) &
        (df['Open'] < df['Open'].shift(1)) & (df['Open'] > df['Close'].shift(1)) &
        (df['Open'].shift(1) < df['Open'].shift(2)) & (df['Open'].shift(1) > df['Close'].shift(2))
    )
    return df

def _detect_three_inside(df):
    df['Three_Inside_Up'] = (
        df['Is_Bearish'].shift(2) & df['Is_Bullish'].shift(1) & df['Is_Bullish'] &
        (df['High'].shift(1) < df['Open'].shift(2)) & (df['Low'].shift(1) > df['Close'].shift(2)) &
        (df['Close'] > df['Close'].shift(1))
    )
    # FIX #3: prev(2) เป็น "ขาว" -> ขอบ = Close.shift(2)/Open.shift(2) + ยืนยันหลุด Low แท่งแรก
    df['Three_Inside_Down'] = (
        df['Is_Bullish'].shift(2) & df['Is_Bearish'].shift(1) & df['Is_Bearish'] &
        (df['High'].shift(1) < df['Close'].shift(2)) &
        (df['Low'].shift(1) > df['Open'].shift(2)) &
        (df['Close'] < df['Low'].shift(2))
    )
    return df

def _detect_three_line_strike(df):
    if len(df) < 4:
        df['Three_Line_Strike_Bullish'] = False
        df['Three_Line_Strike_Bearish'] = False
        return df
    # FIX #8: ลำดับถูกต้อง — Bullish TLS = 3 แท่งขาวไต่ขึ้น -> แท่งดำ 1 แท่งกลืนทั้งหมด (continuation ขาขึ้น)
    df['Three_Line_Strike_Bullish'] = (
        df['Is_Bullish'].shift(3) & df['Is_Bullish'].shift(2) & df['Is_Bullish'].shift(1) &
        (df['Close'].shift(2) > df['Close'].shift(3)) &
        (df['Close'].shift(1) > df['Close'].shift(2)) &
        df['Is_Bearish'] &
        (df['Open'] > df['Close'].shift(1)) &
        (df['Close'] < df['Open'].shift(3))
    )
    df['Three_Line_Strike_Bearish'] = (
        df['Is_Bearish'].shift(3) & df['Is_Bearish'].shift(2) & df['Is_Bearish'].shift(1) &
        (df['Close'].shift(2) < df['Close'].shift(3)) &
        (df['Close'].shift(1) < df['Close'].shift(2)) &
        df['Is_Bullish'] &
        (df['Open'] < df['Close'].shift(1)) &
        (df['Close'] > df['Open'].shift(3))
    )
    return df

def _detect_three_outside(df):
    bullish_engulf = (
        df['Is_Bearish'].shift(1) & df['Is_Bullish'] &
        (df['Close'] > df['Open'].shift(1)) & (df['Open'] < df['Close'].shift(1))
    )
    df['Three_Outside_Up'] = bullish_engulf.shift(1) & df['Is_Bullish'] & (df['Close'] > df['Close'].shift(1))
    bearish_engulf = (
        df['Is_Bullish'].shift(1) & df['Is_Bearish'] &
        (df['Close'] < df['Open'].shift(1)) & (df['Open'] > df['Close'].shift(1))
    )
    df['Three_Outside_Down'] = bearish_engulf.shift(1) & df['Is_Bearish'] & (df['Close'] < df['Close'].shift(1))
    return df

def _detect_three_stars_south(df):
    df['Three_Stars_in_the_South'] = (
        df['Is_Bearish'] & df['Is_Bearish'].shift(1) & df['Is_Bearish'].shift(2) &
        (df['Lower_Shadow'] > df['Lower_Shadow'].shift(1)) &
        (df['Lower_Shadow'].shift(1) > df['Lower_Shadow'].shift(2))
    )
    return df

def _detect_three_white_soldiers(df):
    df['Three_White_Soldiers'] = (
        df['Is_Bullish'] & df['Is_Bullish'].shift(1) & df['Is_Bullish'].shift(2) &
        (df['Close'] > df['Close'].shift(1)) & (df['Close'].shift(1) > df['Close'].shift(2)) &
        (df['Open'] > df['Open'].shift(1)) & (df['Open'] < df['Close'].shift(1)) &
        (df['Open'].shift(1) > df['Open'].shift(2)) & (df['Open'].shift(1) < df['Close'].shift(2))
    )
    return df

# (_detect_thrusting เดิมถูกลบ — สี/ทิศทางผิดตำรา รวมอยู่ใน _detect_in_on_neck_thrusting แล้ว)

def _detect_tri_star(df):
    df['Tri_Star_Bullish'] = (
        df['Is_Doji'] & df['Is_Doji'].shift(1) & df['Is_Doji'].shift(2) &
        (df['Low'] > df['High'].shift(2))
    )
    df['Tri_Star_Bearish'] = (
        df['Is_Doji'] & df['Is_Doji'].shift(1) & df['Is_Doji'].shift(2) &
        (df['High'] < df['Low'].shift(2))
    )
    return df

def _detect_two_crows(df):
    df['Two_Crows'] = (
        df['Is_Bullish'].shift(2) & df['Is_Bearish'].shift(1) & df['Is_Bearish'] &
        (df['Low'].shift(1) > df['High'].shift(2)) & (df['Open'] > df['High'].shift(1)) &
        (df['Close'] < df['Close'].shift(1)) & (df['Close'] > df['Open'].shift(2))
    )
    return df

def _detect_unique_three_river_bottom(df):
    df['Unique_Three_River_Bottom'] = (
        df['Is_Bearish'].shift(2) & df['Is_Doji'].shift(1) & df['Is_Bullish'] &
        (df['Low'].shift(1) > df['Low'].shift(2)) & (df['Close'] > df['Close'].shift(2))
    )
    return df

def _detect_upside_gap_methods(df):
    if len(df) < 4:
        df['Upside_Gap_Three_Methods'] = False
        return df
    df['Upside_Gap_Three_Methods'] = (
        df['Is_Bullish'].shift(3) & df['Is_Bullish'].shift(2) &
        (df['Low'].shift(2) > df['High'].shift(3)) &
        df['Is_Bearish'].shift(1) & df['Is_Bullish'] & (df['Low'] > df['High'].shift(1))
    )
    return df

def _detect_upside_tasuki_gap(df):
    df['Upside_Tasuki_Gap'] = (
        df['Is_Bullish'].shift(2) & df['Is_Bullish'].shift(1) & df['Is_Bearish'] &
        (df['Low'].shift(1) > df['High'].shift(2)) &
        (df['Open'] > df['Close'].shift(1)) & (df['Close'] < df['Open'].shift(2))
    )
    return df

def _detect_upside_gap_two_crows(df):
    df['Upside_Gap_Two_Crows'] = (
        df['Is_Bullish'].shift(2) & df['Is_Bearish'].shift(1) & df['Is_Bearish'] &
        (df['Low'].shift(1) > df['High'].shift(2)) &
        (df['Open'] > df['Close'].shift(1)) &
        (df['Close'] < df['Close'].shift(1)) & (df['Close'] > df['High'].shift(2))
    )
    return df

# ------------------------------------------------------------
# ฟังก์ชันหลัก scan_candlestick_patterns (รองรับ point)
# ------------------------------------------------------------
def scan_candlestick_patterns(df, add_details=True, point=0.0001, drop_last=False):
    required = ['Open', 'High', 'Low', 'Close']
    if not all(col in df.columns for col in required):
        raise ValueError(f"DataFrame ต้องมีคอลัมน์: {required}")
    
    df_work = df.copy()
    if drop_last and len(df_work) > 1:
        # FIX #10: ตัดแท่งสุดท้าย (ยังไม่ปิด) ทิ้ง กัน look-ahead / repaint
        df_work = df_work.iloc[:-1]
    df_work = _add_candle_features(df_work, point)
    
    # เรียกฟังก์ชันตรวจจับทั้งหมด
    df_work = _detect_abandoned_baby(df_work)
    df_work = _detect_advance_block(df_work)
    df_work = _detect_belt_hold(df_work, point)
    df_work = _detect_breakaway(df_work)
    df_work = _detect_concealing_baby_swallow(df_work)
    df_work = _detect_dark_cloud_cover(df_work)
    df_work = _detect_deliberation(df_work)
    df_work = _detect_doji_star(df_work, point)
    df_work = _detect_dragonfly_gravestone_doji(df_work)
    df_work = _detect_downside_gap_methods(df_work)
    df_work = _detect_downside_tasuki_gap(df_work)
    df_work = _detect_engulfing(df_work, point)
    df_work = _detect_evening_doji_star(df_work)
    df_work = _detect_evening_star(df_work)
    df_work = _detect_falling_three_methods(df_work)
    df_work = _detect_hammer_hanging_man(df_work)
    df_work = _detect_harami(df_work)
    df_work = _detect_harami_cross(df_work)
    df_work = _detect_homing_pigeon(df_work)
    df_work = _detect_identical_three_crows(df_work)
    df_work = _detect_in_on_neck_thrusting(df_work, point)
    df_work = _detect_inverted_hammer(df_work)
    df_work = _detect_kicking(df_work)
    df_work = _detect_ladder_bottom(df_work)
    df_work = _detect_mat_hold(df_work)
    df_work = _detect_matching_low(df_work)
    df_work = _detect_meeting_lines(df_work)
    df_work = _detect_morning_doji_star(df_work)
    df_work = _detect_morning_star(df_work)
    df_work = _detect_piercing_line(df_work)
    df_work = _detect_rising_three_methods(df_work)
    df_work = _detect_separating_lines(df_work)
    df_work = _detect_shooting_star(df_work)
    df_work = _detect_side_by_side_white(df_work)
    df_work = _detect_stick_sandwich(df_work)
    df_work = _detect_three_black_crows(df_work)
    df_work = _detect_three_inside(df_work)
    df_work = _detect_three_line_strike(df_work)
    df_work = _detect_three_outside(df_work)
    df_work = _detect_three_stars_south(df_work)
    df_work = _detect_three_white_soldiers(df_work)
    df_work = _detect_tri_star(df_work)
    df_work = _detect_two_crows(df_work)
    df_work = _detect_unique_three_river_bottom(df_work)
    df_work = _detect_upside_gap_methods(df_work)
    df_work = _detect_upside_tasuki_gap(df_work)
    df_work = _detect_upside_gap_two_crows(df_work)
    
    pattern_columns = [col for col in df_work.columns if col in PATTERN_DEFINITIONS]
    for c in pattern_columns:
        df_work[c] = df_work[c].fillna(False).astype(bool)
    
    if not pattern_columns:
        df_work['Pattern_Signal'] = 'No Pattern'
        df_work['Pattern_Trend'] = ''
        df_work['Pattern_Type'] = ''
        df_work['Pattern_Reliability'] = ''
        df_work['Pattern_Count'] = 0
        return df_work

    if not add_details:
        return df_work

    # ---- FIX #9: vectorized summary (แทน for-loop + .loc เดิมที่ช้ามาก) ----
    rel_rank = {'High': 4, 'Moderate': 3, 'Low/Moderate': 2, 'Low': 1}
    M = df_work[pattern_columns].to_numpy(dtype=bool)              # (n, k)
    ranks = np.array([rel_rank.get(PATTERN_DEFINITIONS[c]['reliability'], 0)
                      for c in pattern_columns], dtype=float)      # (k,)
    scored = np.where(M, ranks[None, :], -1.0)
    best_idx = scored.argmax(axis=1)
    has_any = M.any(axis=1)

    names = np.array([c.replace('_', ' ') for c in pattern_columns])
    trend = np.array([PATTERN_DEFINITIONS[c]['trend'] for c in pattern_columns])
    ptype = np.array([PATTERN_DEFINITIONS[c]['type'] for c in pattern_columns])
    rel = np.array([PATTERN_DEFINITIONS[c]['reliability'] for c in pattern_columns])

    df_work['Pattern_Signal'] = np.where(has_any, names[best_idx], 'No Pattern')
    df_work['Pattern_Trend'] = np.where(has_any, trend[best_idx], '')
    df_work['Pattern_Type'] = np.where(has_any, ptype[best_idx], '')
    df_work['Pattern_Reliability'] = np.where(has_any, rel[best_idx], '')
    df_work['Pattern_Count'] = M.sum(axis=1)
    return df_work

# ------------------------------------------------------------
# ฟังก์ชันใหม่: score_pattern และ scan_with_score
# ------------------------------------------------------------
def score_pattern(row, config):
    if row['Pattern_Signal'] == 'No Pattern':
        return 0.0, 0.0
    reliability_weights = {
        'High': config.get('weight_high', 4.0),
        'Moderate': config.get('weight_moderate', 2.0),
        'Low/Moderate': config.get('weight_low_moderate', 1.0),
        'Low': config.get('weight_low', 0.5)
    }
    base = reliability_weights.get(row['Pattern_Reliability'], 1.0)
    if row['Pattern_Type'] == 'Reversal':
        base *= config.get('reversal_multiplier', 1.5)
    if row['Pattern_Trend'] == 'Bullish':
        return base, 0.0
    elif row['Pattern_Trend'] == 'Bearish':
        return 0.0, base
    return 0.0, 0.0

def scan_with_score(df, config, point=0.0001):
    scanned = scan_candlestick_patterns(df, add_details=True, point=point)
    last = scanned.iloc[-1]
    buy, sell = score_pattern(last, config)
    patterns = [last['Pattern_Signal']] if last['Pattern_Signal'] != 'No Pattern' else []
    return buy, sell, patterns

# ------------------------------------------------------------
# ฟังก์ชันกรองสัญญาณตาม reliability
# ------------------------------------------------------------
def get_signals_summary(df_scanned, min_reliability='Low'):
    rel_order = ['Low', 'Low/Moderate', 'Moderate', 'High']
    if min_reliability not in rel_order:
        raise ValueError("min_reliability ต้องเป็น Low, Low/Moderate, Moderate, High")
    min_idx = rel_order.index(min_reliability)
    def keep(row):
        if row['Pattern_Signal'] == 'No Pattern':
            return False
        rel = row['Pattern_Reliability']
        if rel not in rel_order:
            return False
        return rel_order.index(rel) >= min_idx
    mask = df_scanned.apply(keep, axis=1)
    return df_scanned.loc[mask].copy()

# ------------------------------------------------------------
# 🔥 NEW: get_candlestick_signal (สำหรับ MPN)
# ------------------------------------------------------------
# ------------------------------------------------------------
# 🔥 NEW: get_candlestick_signal (สำหรับ MPN) - ปรับปรุงให้แข็งแรงขึ้น
# ------------------------------------------------------------
def get_candlestick_signal(df, point=None, min_reliability='Low', config=None):
    """
    สรุปสัญญาณจากแท่งเทียนล่าสุด พร้อมความเชื่อมั่น
    - point: ค่าความละเอียดของราคา (ถ้าไม่ระบุจะคำนวณจาก ATR)
    - min_reliability: กรองเฉพาะรูปแบบที่มีความน่าเชื่อถือขั้นต่ำ
    - config: dict สำหรับปรับน้ำหนัก
    คืนค่า: (signal, confidence, pattern_name, reliability)
    """
    if config is None:
        config = {}
    
    # ตรวจสอบข้อมูลเบื้องต้น
    if df is None or len(df) < 3:
        return 0, 0.0, None, None

    # ตรวจสอบและแปลงชื่อคอลัมน์ให้เป็นมาตรฐาน
    required = ['Open', 'High', 'Low', 'Close']
    rename_map = {}
    for old, new in [('open','Open'), ('high','High'), ('low','Low'), ('close','Close')]:
        if old in df.columns and new not in df.columns:
            rename_map[old] = new
    if rename_map:
        df = df.rename(columns=rename_map)
    
    # ถ้ายังไม่มีคอลัมน์ที่ต้องการ ให้สร้างจากข้อมูลที่มี (กรณีฉุกเฉิน)
    if not all(col in df.columns for col in required):
        # ถ้ามีแค่ close ให้จำลอง open, high, low
        if 'close' in df.columns:
            close = df['close']
            df['Open'] = close.shift(1).fillna(close)
            df['High'] = close
            df['Low'] = close
            df['Close'] = close
        else:
            return 0, 0.0, None, None

    # คำนวณ point จาก ATR ถ้าไม่ได้ระบุ
    if point is None:
        if 'High' in df.columns and 'Low' in df.columns:
            atr_series = (df['High'] - df['Low']).rolling(14, min_periods=1).mean()
            atr = atr_series.iloc[-1] if not atr_series.empty else 0.0
            point = atr * 0.1 if atr > 0 else 0.0001
        else:
            point = 0.0001

    # สแกนรูปแบบแท่งเทียน
    try:
        scanned = scan_candlestick_patterns(df, add_details=True, point=point)
    except Exception:
        return 0, 0.0, None, None

    if scanned is None or scanned.empty:
        return 0, 0.0, None, None

    last = scanned.iloc[-1]
    if last['Pattern_Signal'] == 'No Pattern':
        return 0, 0.0, None, None

    # คำนวณคะแนนซื้อ/ขาย
    buy_score, sell_score = score_pattern(last, config)
    if buy_score > sell_score:
        signal = 1
        confidence = min(100, buy_score * 20)
    elif sell_score > buy_score:
        signal = -1
        confidence = min(100, sell_score * 20)
    else:
        signal = 0
        confidence = 0

    # กรองตามความน่าเชื่อถือ
    rel_order = ['Low', 'Low/Moderate', 'Moderate', 'High']
    if min_reliability in rel_order and last['Pattern_Reliability'] in rel_order:
        if rel_order.index(last['Pattern_Reliability']) < rel_order.index(min_reliability):
            return 0, 0.0, last['Pattern_Signal'], last['Pattern_Reliability']

    return signal, confidence, last['Pattern_Signal'], last['Pattern_Reliability']

# ------------------------------------------------------------
# ตัวอย่างการใช้งาน (ทดสอบ)
# ------------------------------------------------------------
if __name__ == "__main__":
    data = {
        'Open': [100, 102, 101, 103, 105, 104, 106],
        'High': [105, 104, 103, 107, 108, 107, 109],
        'Low': [99, 100, 100, 102, 104, 103, 105],
        'Close': [102, 101, 102, 106, 107, 105, 108]
    }
    df = pd.DataFrame(data)
    scanned = scan_candlestick_patterns(df)
    print(scanned[['Open', 'High', 'Low', 'Close', 'Pattern_Signal', 'Pattern_Trend', 'Pattern_Type', 'Pattern_Reliability']])