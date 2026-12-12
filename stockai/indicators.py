"""技术指标计算（纯 pandas 实现，无 TA-Lib 依赖）。"""

import pandas as pd


def rsi(close, n=14):
    d = close.diff()
    up = d.clip(lower=0).rolling(n).mean()
    dn = (-d.clip(upper=0)).rolling(n).mean()
    rs = up / dn.replace(0, 1e-9)
    return 100 - 100 / (1 + rs)


def add_indicators(df):
    """在 DataFrame 上追加常用技术指标列。"""
    df = df.copy()
    c, h, l, v = df["close"], df["high"], df["low"], df["volume"]

    for n in (5, 10, 20, 60):
        df[f"ma{n}"] = c.rolling(n).mean()

    ema12 = c.ewm(span=12, adjust=False).mean()
    ema26 = c.ewm(span=26, adjust=False).mean()
    df["dif"] = ema12 - ema26
    df["dea"] = df["dif"].ewm(span=9, adjust=False).mean()
    df["macd"] = (df["dif"] - df["dea"]) * 2
    df["macd_hist_prev"] = df["macd"].shift(1)

    df["rsi14"] = rsi(c, 14)

    m20 = c.rolling(20).mean()
    s20 = c.rolling(20).std()
    df["boll_up"] = m20 + 2 * s20
    df["boll_dn"] = m20 - 2 * s20
    df["boll_pos"] = (c - df["boll_dn"]) / (df["boll_up"] - df["boll_dn"]).replace(0, 1e-9)

    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    df["atr"] = tr.rolling(14).mean()
    df["atr_pct"] = df["atr"] / c.replace(0, 1e-9)

    df["vol_ma5"] = v.rolling(5).mean()
    df["vol_ma20"] = v.rolling(20).mean()
    df["vol_ratio"] = v / df["vol_ma20"].replace(0, 1e-9)

    df["mom20"] = c / c.shift(20) - 1
    df["mom60"] = c / c.shift(60) - 1
    df["vol20"] = c.pct_change().rolling(20).std()
    df["ret1"] = c.pct_change()
    return df


def tech_score(df, i):
    """单日技术面打分，范围约 -1 ~ 1，越大越偏多。"""
    if i < 60:
        return 0.0
    r = df.iloc[i]
    prev = df.iloc[i - 1]
    score = 0.0
    w = 0.0

    # 1) 均线多头排列
    if pd.notna(r["ma20"]) and pd.notna(r["ma60"]):
        s = 0.0
        if r["close"] > r["ma5"]: s += 0.25
        if r["ma5"] > r["ma10"]: s += 0.25
        if r["ma10"] > r["ma20"]: s += 0.25
        if r["ma20"] > r["ma60"]: s += 0.25
        score += (s - 0.5) * 2 * 0.30
        w += 0.30

    # 2) MACD 金叉 / 死叉
    if pd.notna(r["dif"]) and pd.notna(prev["dif"]):
        cross_up = prev["dif"] <= prev["dea"] and r["dif"] > r["dea"]
        cross_dn = prev["dif"] >= prev["dea"] and r["dif"] < r["dea"]
        s = 0.5
        if cross_up: s = 1.0
        elif cross_dn: s = 0.0
        elif r["dif"] > r["dea"]: s = 0.7
        else: s = 0.3
        score += (s - 0.5) * 2 * 0.25
        w += 0.25

    # 3) RSI：超卖加分、超买减分
    if pd.notna(r["rsi14"]):
        x = r["rsi14"]
        if x < 30: s = 1.0
        elif x < 45: s = 0.7
        elif x <= 65: s = 0.5
        elif x <= 75: s = 0.3
        else: s = 0.0
        score += (s - 0.5) * 2 * 0.20
        w += 0.20

    # 4) 布林带位置（避免追高）
    if pd.notna(r["boll_pos"]):
        x = min(max(r["boll_pos"], 0), 1)
        s = 1.0 - abs(x - 0.35) / 0.65  # 越接近下轨越好
        score += (s - 0.5) * 2 * 0.15
        w += 0.15

    # 5) 量能配合
    if pd.notna(r["vol_ratio"]):
        x = r["vol_ratio"]
        s = 0.5
        if 1.2 <= x <= 2.5: s = 0.85
        elif 0.8 <= x < 1.2: s = 0.55
        elif x > 3: s = 0.3
        else: s = 0.4
        score += (s - 0.5) * 2 * 0.10
        w += 0.10

    return float(score / w) if w else 0.0
