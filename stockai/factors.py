"""多因子打分：动量、波动率、量能、趋势强度。"""

import pandas as pd


def factor_score(df, i):
    """单日多因子打分，范围 -1 ~ 1。"""
    if i < 60:
        return 0.0
    r = df.iloc[i]
    score = 0.0
    w = 0.0

    # 1) 20 日动量：温和上涨最优，暴涨追高扣分
    if pd.notna(r["mom20"]):
        x = r["mom20"]
        if 0.03 <= x <= 0.15: s = 0.85
        elif 0.15 < x <= 0.30: s = 0.6
        elif 0 <= x < 0.03: s = 0.55
        elif x > 0.30: s = 0.25          # 短期过热
        elif -0.08 <= x < 0: s = 0.4
        else: s = 0.15
        score += (s - 0.5) * 2 * 0.30
        w += 0.30

    # 2) 60 日动量：中期趋势方向
    if pd.notna(r["mom60"]):
        x = r["mom60"]
        s = 0.5 + max(-0.5, min(0.5, x * 2))
        score += (s - 0.5) * 2 * 0.25
        w += 0.25

    # 3) 低波动加分（波动越低越稳）
    if pd.notna(r["vol20"]):
        x = r["vol20"]
        if x < 0.015: s = 0.85
        elif x < 0.025: s = 0.6
        elif x < 0.04: s = 0.45
        else: s = 0.2
        score += (s - 0.5) * 2 * 0.25
        w += 0.25

    # 4) 量能温和放大
    if pd.notna(r["vol_ratio"]):
        x = r["vol_ratio"]
        s = 0.5
        if 1.1 <= x <= 2.0: s = 0.8
        elif 0.9 <= x < 1.1: s = 0.55
        elif x > 2.5: s = 0.3
        else: s = 0.4
        score += (s - 0.5) * 2 * 0.20
        w += 0.20

    return float(score / w) if w else 0.0
