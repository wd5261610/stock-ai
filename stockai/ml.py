"""机器学习打分：用梯度提升树预测未来 N 日上涨概率。

滚动训练，避免使用未来数据。回测中每 retrain_every 个交易日重训一次。
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

FEATURES = [
    "ret1", "mom20", "mom60", "vol20", "rsi14", "boll_pos",
    "vol_ratio", "atr_pct", "macd", "ma_spread", "close_ma20",
]


def _prepare(df):
    x = df.copy()
    x["ma_spread"] = (x["ma5"] - x["ma20"]) / x["ma20"].replace(0, 1e-9)
    x["close_ma20"] = x["close"] / x["ma20"].replace(0, 1e-9) - 1
    return x


def _features(df):
    return _prepare(df)[FEATURES]


class MLScorer:
    def __init__(self, cfg):
        self.cfg = cfg.get("ml", {})
        self.enabled = bool(self.cfg.get("enabled", False))
        self.label_days = int(self.cfg.get("label_days", 5))
        self.min_samples = int(self.cfg.get("min_samples", 400))
        self.retrain_every = int(self.cfg.get("retrain_every", 20))
        self._cache = {}

    def _train(self, df, i):
        """用 [0, i] 区间训练，标签为未来 label_days 日收益是否为正。"""
        n = self.label_days
        sub = _prepare(df.iloc[: i + 1])
        sub["fwd_ret"] = sub["close"].shift(-n) / sub["close"] - 1
        train = sub.dropna(subset=FEATURES + ["fwd_ret"])
        if len(train) < self.min_samples:
            return None
        X = train[FEATURES].values.astype(float)
        y = (train["fwd_ret"] > 0).astype(int).values
        if len(np.unique(y)) < 2:
            return None
        model = HistGradientBoostingClassifier(
            max_depth=3, max_iter=120, learning_rate=0.06,
            l2_regularization=1.0, random_state=42,
        )
        model.fit(X, y)
        return model

    def score(self, key, df, i):
        """返回 -1 ~ 1 的 ML 打分；样本不足或关闭时返回 0。"""
        if not self.enabled or i < 80:
            return 0.0
        block = i // max(1, self.retrain_every)
        ck = (key, block)
        if ck not in self._cache:
            self._cache[ck] = self._train(df, i)
            if len(self._cache) > 400:  # 控制内存
                self._cache.pop(next(iter(self._cache)))
        model = self._cache[ck]
        if model is None:
            return 0.0
        x = _features(df.iloc[[i]]).values.astype(float)
        if np.isnan(x).any():
            return 0.0
        try:
            p = float(model.predict_proba(x)[0][1])
        except Exception:
            return 0.0
        return (p - 0.5) * 2
