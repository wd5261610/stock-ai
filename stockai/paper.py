"""模拟盘：用真实行情、虚拟资金，每日收盘后跑一次并记账。

状态持久化在 state/portfolio.json，成交与净值分别写入 state/trades.csv、state/equity.csv。
"""

import json
import os

import pandas as pd

from .config import dirs
from .data import load_universe
from .engine import Portfolio
from .ml import MLScorer
from .strategy import prepare, score_one, trend_ok


def _state_file():
    return os.path.join(dirs()["state"], "portfolio.json")


def load_state(cfg):
    p = _state_file()
    if os.path.exists(p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"cash": float(cfg["initial_cash"]), "positions": {},
            "last_date": None, "initial_cash": float(cfg["initial_cash"])}


def save_state(st):
    with open(_state_file(), "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=2)


def _to_portfolio(st):
    pf = Portfolio(st["cash"])
    pf.positions = {}
    for code, p in st.get("positions", {}).items():
        pf.positions[code] = dict(p)
    return pf


def run_paper(cfg, refresh=True, log=print):
    st = load_state(cfg)
    stg = cfg["strategy"]

    log("更新行情...")
    raw = load_universe(cfg, refresh=refresh, log=log)
    frames = {}
    for code, (name, df) in raw.items():
        d = prepare(df)
        if len(d) < 80:
            continue
        frames[code] = (name, d)
    if not frames:
        raise RuntimeError("没有可用行情数据")

    latest = max(d["date"].iloc[-1] for _, d in frames.values())
    if st.get("last_date") == str(latest.date()):
        log(f"{latest.date()} 已运行过，跳过")
        return st

    pf = _to_portfolio(st)
    ml = MLScorer(cfg)
    buy_th = float(stg.get("buy_threshold", 0.2))
    sell_th = float(stg.get("sell_threshold", -0.05))
    trend_filter = bool(stg.get("trend_filter", False))
    trend_ma = int(stg.get("trend_ma", 60))
    stop_loss = float(cfg.get("stop_loss", -0.08))
    take_profit = cfg.get("take_profit")
    maxpos = int(cfg.get("max_positions", 5))
    weight = float(cfg.get("position_weight", 0.2))

    close_px, sig = {}, {}
    for code, (name, d) in frames.items():
        last = d.iloc[-1]
        if last["date"] != latest:
            continue
        close_px[code] = float(last["close"])
        sig[code], _ = score_one(d, len(d) - 1, stg, ml, code)

    # 卖出
    for code in list(pf.positions):
        if code not in close_px:
            continue
        p = pf.positions[code]
        price = close_px[code]
        ret = price / p["cost"] - 1
        reason = None
        if ret <= stop_loss:
            reason = "止损"
        elif take_profit and ret >= float(take_profit):
            reason = "止盈"
        elif sig.get(code, 0) < sell_th:
            reason = "信号转弱"
        if reason:
            pf.sell(code, price, latest, cfg, reason)

    # 买入
    nav = pf.value(close_px)
    cands = [(c, s) for c, s in sig.items()
             if c not in pf.positions and s >= buy_th
             and (not trend_filter
                  or trend_ok(frames[c][1], len(frames[c][1]) - 1, trend_ma))]
    cands.sort(key=lambda x: -x[1])
    for code, s in cands:
        if len(pf.positions) >= maxpos:
            break
        budget = min(pf.cash, nav * weight)
        pf.buy(code, frames[code][0], close_px[code], latest, budget, cfg)

    # 落盘
    st["cash"] = round(pf.cash, 2)
    st["positions"] = {c: {**p, "buy_date": str(p["buy_date"]),
                           "last_price": close_px.get(c, p["cost"])}
                       for c, p in pf.positions.items()}
    st["last_date"] = str(latest.date())
    st["nav"] = round(pf.value(close_px), 2)
    save_state(st)

    d = dirs()
    if pf.trades:
        tdf = pd.DataFrame(pf.trades)
        tf = os.path.join(d["state"], "trades.csv")
        tdf.to_csv(tf, mode="a", header=not os.path.exists(tf),
                   index=False, encoding="utf-8-sig")
    eq = pd.DataFrame([{"date": str(latest.date()), "nav": st["nav"],
                        "cash": st["cash"], "positions": len(pf.positions)}])
    ef = os.path.join(d["state"], "equity.csv")
    eq.to_csv(ef, mode="a", header=not os.path.exists(ef),
              index=False, encoding="utf-8-sig")

    print_paper(st)
    return st


def print_paper(st):
    nav = st.get("nav", st.get("cash", 0))
    init = st.get("initial_cash", 1) or 1
    print("\n" + "=" * 46)
    print(f"  模拟盘 · {st.get('last_date')}")
    print("=" * 46)
    print(f"  总资产 {nav:>12,.2f}   现金 {st['cash']:>12,.2f}")
    print(f"  累计收益 {(nav / init - 1) * 100:>9.2f}%   持仓 {len(st['positions'])} 只")
    for code, p in st["positions"].items():
        cost = p.get("cost", 0)
        px = p.get("last_price", cost)
        pnl = (px / cost - 1) * 100 if cost else 0
        print(f"    {code} {p.get('name','')}  {p['shares']}股  "
              f"成本 {cost:.3f}  买入 {p['buy_date']}  浮动 {pnl:+.2f}%")
    print("=" * 46 + "\n")
