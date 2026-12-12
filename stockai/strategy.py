"""策略层：把技术面、多因子、ML、情绪合成为综合分与买卖信号。"""

import pandas as pd

from .factors import factor_score
from .indicators import add_indicators, tech_score


def trend_ok(df, i, ma=60):
    """趋势过滤：收盘价须站上均线才允许开仓。"""
    if i < 0:
        return False
    col = f"ma{ma}"
    if col not in df.columns:
        return True
    r = df.iloc[i]
    return bool(pd.notna(r[col]) and r["close"] > r[col])


def prepare(df):
    """统一预处理：补齐指标列。"""
    return add_indicators(df)


def score_one(df, i, stg, ml_scorer=None, ml_key="", sentiment=0.0):
    """单标的单日综合打分，返回 (total, detail)。"""
    t = tech_score(df, i)
    f = factor_score(df, i)
    m = ml_scorer.score(ml_key, df, i) if ml_scorer else 0.0
    s = sentiment

    w = {
        "tech": float(stg.get("tech_weight", 0.35)),
        "factor": float(stg.get("factor_weight", 0.25)),
        "ml": float(stg.get("ml_weight", 0.2)),
        "sent": float(stg.get("sentiment_weight", 0.2)) if s != 0 else 0.0,
    }
    total_w = w["tech"] + w["factor"] + w["ml"] + w["sent"]
    if total_w <= 0:
        total_w = 1.0
    total = (t * w["tech"] + f * w["factor"] + m * w["ml"] + s * w["sent"]) / total_w
    return float(total), {"tech": t, "factor": f, "ml": m, "sent": s}
