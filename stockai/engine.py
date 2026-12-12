"""回测与撮合引擎：T+1、涨跌停限制、佣金/印花税/过户费。"""

import os
import json

import pandas as pd

from .config import dirs
from .data import load_universe
from .ml import MLScorer
from .strategy import prepare, score_one, trend_ok


class Portfolio:
    def __init__(self, cash):
        self.cash = float(cash)
        self.positions = {}   # code -> {shares, cost, buy_date, name}
        self.trades = []      # 成交记录

    def value(self, prices):
        v = self.cash
        for code, p in self.positions.items():
            v += p["shares"] * prices.get(code, p["cost"])
        return v

    def buy(self, code, name, price, date, budget, cfg):
        if price <= 0 or budget <= 0:
            return False
        shares = int(budget / price / 100) * 100
        while shares >= 100:
            amount = shares * price
            fee = _buy_fee(amount, cfg)
            if amount + fee <= self.cash:
                break
            shares -= 100
        if shares < 100:
            return False
        amount = shares * price
        fee = _buy_fee(amount, cfg)
        self.cash -= amount + fee
        if code in self.positions:
            old = self.positions[code]
            total = old["shares"] + shares
            old["cost"] = (old["cost"] * old["shares"] + amount) / total
            old["shares"] = total
            old["buy_date"] = date
        else:
            self.positions[code] = {"shares": shares, "cost": price,
                                    "buy_date": date, "name": name}
        self.trades.append({"date": str(date.date()), "code": code, "name": name,
                            "action": "BUY", "price": round(price, 3),
                            "shares": shares, "amount": round(amount, 2),
                            "fee": round(fee, 2), "reason": "开仓"})
        return True

    def sell(self, code, price, date, cfg, reason=""):
        p = self.positions.get(code)
        if not p or price <= 0:
            return False
        shares = p["shares"]
        amount = shares * price
        fee = _sell_fee(amount, cfg)
        self.cash += amount - fee
        pnl = amount - fee - p["cost"] * shares
        self.trades.append({"date": str(date.date()), "code": code,
                            "name": p.get("name", ""), "action": "SELL",
                            "price": round(price, 3), "shares": shares,
                            "amount": round(amount, 2), "fee": round(fee, 2),
                            "reason": reason, "pnl": round(pnl, 2)})
        del self.positions[code]
        return True


def _buy_fee(amount, cfg):
    comm = max(amount * cfg.get("commission_rate", 0.00025),
               cfg.get("commission_min", 5.0))
    return comm + amount * cfg.get("transfer_fee", 0.0)


def _sell_fee(amount, cfg):
    comm = max(amount * cfg.get("commission_rate", 0.00025),
               cfg.get("commission_min", 5.0))
    stamp = amount * cfg.get("stamp_duty", 0.001)
    return comm + amount * cfg.get("transfer_fee", 0.0) + stamp


def _signal(df, i, stg, ml, code):
    if i < 0:
        return 0.0
    s, _ = score_one(df, i, stg, ml, code)
    return s


def run_backtest(cfg, refresh=False, log=print, prepared=None, start=None, end=None):
    stg = cfg["strategy"]
    bt = cfg.get("backtest", {})
    start = pd.Timestamp(start or bt.get("start", "2020-01-01"))
    end = pd.Timestamp(end or bt.get("end") or pd.Timestamp.today())

    if prepared is None:
        log(f"加载行情（{start.date()} ~ {end.date()}）...")
        raw = load_universe(cfg, start=start.strftime("%Y%m%d"),
                            end=end.strftime("%Y%m%d"), refresh=refresh, log=log)
        prepared = {code: (name, prepare(df)) for code, (name, df) in raw.items()}

    frames, pos_of = {}, {}
    for code, (name, d) in prepared.items():
        # 指标在全历史上计算，切片后仍保留预热值，避免样本外区间缺 MA60
        sub = d[(d["date"] >= start) & (d["date"] <= end)].reset_index(drop=True)
        if len(sub) < 80:
            continue
        frames[code] = (name, sub)
        pos_of[code] = {dt: i for i, dt in enumerate(sub["date"])}
    if not frames:
        raise RuntimeError("没有可用行情数据")

    ml = MLScorer(cfg)
    pf = Portfolio(cfg["initial_cash"])
    dates = sorted({dt for _, d in frames.values() for dt in d["date"]})
    maxpos = int(cfg.get("max_positions", 5))
    weight = float(cfg.get("position_weight", 0.2))
    buy_th = float(stg.get("buy_threshold", 0.2))
    sell_th = float(stg.get("sell_threshold", -0.05))
    trend_filter = bool(stg.get("trend_filter", False))
    trend_ma = int(stg.get("trend_ma", 60))
    stop_loss = float(cfg.get("stop_loss", -0.08))
    take_profit = cfg.get("take_profit")

    equity = []
    for date in dates:
        rows = {}
        for code, (name, d) in frames.items():
            im = pos_of[code].get(date)
            if im is not None:
                rows[code] = d.iloc[im]
        close_px = {c: float(r["close"]) for c, r in rows.items()}
        open_px = {c: float(r["open"]) for c, r in rows.items()}

        # 当日信号：用前一交易日收盘数据，避免未来函数
        sig = {}
        for code, (name, d) in frames.items():
            im = pos_of[code].get(date)
            if im is None or im < 1:
                continue
            sig[code] = _signal(d, im - 1, stg, ml, code)

        # ---- 卖出 ----
        for code in list(pf.positions):
            p = pf.positions[code]
            if code not in rows or p["buy_date"] >= date:
                continue                      # T+1
            if float(rows[code]["pct_chg"]) <= -9.5:
                continue                      # 跌停封死
            price = open_px[code]
            ret = price / p["cost"] - 1
            reason = None
            if ret <= stop_loss:
                reason = "止损"
            elif take_profit and ret >= float(take_profit):
                reason = "止盈"
            elif sig.get(code, 0) < sell_th:
                reason = "信号转弱"
            if reason:
                pf.sell(code, price, date, cfg, reason)

        # ---- 买入 ----
        nav = pf.value(close_px)
        cands = []
        for c, s in sig.items():
            if c in pf.positions or s < buy_th or c not in rows:
                continue
            if trend_filter:
                im = pos_of[c].get(date)
                # 用前一日收盘判断趋势，与信号口径一致
                if im is None or im < 1 or not trend_ok(frames[c][1], im - 1, trend_ma):
                    continue
            cands.append((c, s))
        cands.sort(key=lambda x: -x[1])
        for code, s in cands:
            if len(pf.positions) >= maxpos:
                break
            if float(rows[code]["pct_chg"]) >= 9.5:
                continue                      # 涨停买不进
            budget = min(pf.cash, nav * weight)
            pf.buy(code, frames[code][0], open_px[code], date, budget, cfg)

        equity.append({
            "date": date,
            "cash": round(pf.cash, 2),
            "nav": round(pf.value(close_px), 2),
            "positions": len(pf.positions),
        })

    eq = pd.DataFrame(equity)
    return {"equity": eq, "trades": pf.trades, "frames": frames, "config": cfg}


def save_backtest(result):
    d = dirs()
    eq = result["equity"]
    eq.to_csv(os.path.join(d["reports"], "backtest_equity.csv"), index=False)
    pd.DataFrame(result["trades"]).to_csv(
        os.path.join(d["reports"], "backtest_trades.csv"), index=False)
    summary = {
        "start": str(eq["date"].iloc[0].date()),
        "end": str(eq["date"].iloc[-1].date()),
        "initial_cash": result["config"]["initial_cash"],
        "final_nav": float(eq["nav"].iloc[-1]),
        "trades": len(result["trades"]),
    }
    with open(os.path.join(d["reports"], "backtest_summary.json"), "w",
              encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    return summary
