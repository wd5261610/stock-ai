"""绩效统计与报告输出。"""

import math

import pandas as pd


def metrics(equity, initial_cash, trades=None):
    eq = equity.copy()
    nav = eq["nav"].astype(float)
    if len(nav) < 2:
        return {}
    total_ret = nav.iloc[-1] / initial_cash - 1
    days = max((eq["date"].iloc[-1] - eq["date"].iloc[0]).days, 1)
    years = days / 365.0
    annual = (1 + total_ret) ** (1 / years) - 1 if years > 0 and total_ret > -1 else -1.0

    ret = nav.pct_change().dropna()
    vol = float(ret.std() * math.sqrt(252)) if len(ret) > 1 else 0.0
    sharpe = (annual - 0.02) / vol if vol > 1e-9 else 0.0

    roll_max = nav.cummax()
    dd = nav / roll_max - 1
    max_dd = float(dd.min())

    out = {
        "总收益": f"{total_ret * 100:.2f}%",
        "年化收益": f"{annual * 100:.2f}%",
        "最大回撤": f"{max_dd * 100:.2f}%",
        "年化波动": f"{vol * 100:.2f}%",
        "夏普比率": f"{sharpe:.2f}",
        "期末净值": f"{nav.iloc[-1]:,.2f}",
        "交易日数": len(nav),
    }
    if trades:
        sells = [t for t in trades if t.get("action") == "SELL"]
        wins = [t for t in sells if t.get("pnl", 0) > 0]
        out["交易笔数"] = f"{len(trades)}（平仓 {len(sells)}）"
        out["胜率"] = f"{(len(wins) / len(sells) * 100) if sells else 0:.1f}%"
        out["平均盈亏"] = (f"{sum(t.get('pnl', 0) for t in sells) / len(sells):,.2f}"
                          if sells else "0.00")
    return out


def print_report(result):
    m = metrics(result["equity"], result["config"]["initial_cash"], result["trades"])
    print("\n" + "=" * 46)
    print("  回测绩效")
    print("=" * 46)
    for k, v in m.items():
        print(f"  {k:<8}{v:>18}")
    print("=" * 46)

    sells = [t for t in result["trades"] if t.get("action") == "SELL"]
    if sells:
        best = max(sells, key=lambda t: t.get("pnl", 0))
        worst = min(sells, key=lambda t: t.get("pnl", 0))
        print(f"  最佳平仓：{best['name']}({best['code']}) {best['pnl']:+,.2f} {best['reason']}")
        print(f"  最差平仓：{worst['name']}({worst['code']}) {worst['pnl']:+,.2f} {worst['reason']}")
    print()


def recent_trades(trades, n=10):
    if not trades:
        return pd.DataFrame()
    return pd.DataFrame(trades).tail(n)
