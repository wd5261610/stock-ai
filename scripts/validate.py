#!/usr/bin/env python3
"""样本外验证：2023-2025 调参，2026 年只做验证。

用法：./venv/bin/python scripts/validate.py
"""

import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stockai.config import load_config
from stockai.data import load_universe
from stockai.engine import run_backtest
from stockai.report import metrics
from stockai.strategy import prepare

IN_START, IN_END = "2023-01-01", "2025-12-31"     # 样本内：调参
OUT_START, OUT_END = "2026-01-01", "2026-12-11"   # 样本外：只验证

GRID = {
    "buy_threshold": [0.15, 0.20, 0.25],
    "sell_threshold": [-0.15, -0.20, -0.30],
}
FIXED = {"trend_filter": True, "trend_ma": 60}


def num(m, key):
    return float(str(m.get(key, "0")).replace("%", "").replace(",", ""))


def evaluate(cfg0, prepared, params, start, end):
    cfg = copy.deepcopy(cfg0)
    cfg["strategy"].update(params)
    res = run_backtest(cfg, prepared=prepared, start=start, end=end,
                       log=lambda *a, **k: None)
    m = metrics(res["equity"], cfg["initial_cash"], res["trades"])
    return m, res


def main():
    cfg0 = load_config()
    print("加载行情并计算指标（只做一次）...")
    raw = load_universe(cfg0, start="20230101", end="20261211",
                        log=lambda *a, **k: None)
    prepared = {c: (n, prepare(d)) for c, (n, d) in raw.items()}
    print(f"已准备 {len(prepared)} 只标的\n")

    print("=" * 78)
    print(f"  样本内扫描（{IN_START} ~ {IN_END}）")
    print("=" * 78)
    print(f"  {'买入阈值':<8}{'卖出阈值':<10}{'总收益':>9}{'年化':>9}"
          f"{'回撤':>9}{'夏普':>8}{'交易':>7}{'胜率':>8}")

    best = None
    for buy in GRID["buy_threshold"]:
        for sell in GRID["sell_threshold"]:
            params = {**FIXED, "buy_threshold": buy, "sell_threshold": sell}
            m, res = evaluate(cfg0, prepared, params, IN_START, IN_END)
            ret, ann = num(m, "总收益"), num(m, "年化收益")
            dd, sh = num(m, "最大回撤"), num(m, "夏普比率")
            n_tr = len(res["trades"])
            win = num(m, "胜率")
            print(f"  {buy:<12.2f}{sell:<12.2f}{ret:>8.2f}%{ann:>8.2f}%"
                  f"{dd:>8.2f}%{sh:>8.2f}{n_tr:>7}{win:>7.1f}%")
            score = sh if n_tr >= 20 else -99   # 交易过少不参与择优
            if best is None or score > best[0]:
                best = (score, params, m)

    print("-" * 78)
    _, bparams, bm = best
    print(f"  样本内最优参数：买入 {bparams['buy_threshold']:.2f}　"
          f"卖出 {bparams['sell_threshold']:.2f}　"
          f"总收益 {bm['总收益']}　夏普 {bm['夏普比率']}")

    print()
    print("=" * 78)
    print(f"  样本外验证（{OUT_START} ~ {OUT_END}）— 参数来自上方样本内，未用样本外数据调参")
    print("=" * 78)
    mo, reso = evaluate(cfg0, prepared, bparams, OUT_START, OUT_END)
    for k in ["总收益", "年化收益", "最大回撤", "年化波动", "夏普比率",
              "期末净值", "交易日数", "交易笔数", "胜率"]:
        if k in mo:
            print(f"  {k:<8}{mo[k]:>18}")
    print("=" * 78)

    # 对照：同一区间买入持有沪深300ETF
    bm_code = cfg0.get("backtest", {}).get("benchmark", "510300")
    print(f"\n  同区间基准：{bm_code} 买入持有")
    if bm_code in prepared:
        d = prepared[bm_code][1]
        seg = d[(d["date"] >= OUT_START) & (d["date"] <= OUT_END)]
        if len(seg) > 1:
            r = seg["close"].iloc[-1] / seg["close"].iloc[0] - 1
            print(f"  区间收益 {r * 100:.2f}%")

    print(f"\n  样本外成交量 {len(reso['trades'])} 笔，"
          f"交易样本较少，结论仅供参考。\n")


if __name__ == "__main__":
    main()
