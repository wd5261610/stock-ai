#!/usr/bin/env python3
"""命令行入口。

用法：
  python cli.py fetch            更新行情缓存
  python cli.py backtest         跑回测并输出绩效
  python cli.py backtest --refresh   强制重拉数据后回测
  python cli.py paper            跑一次模拟盘（每日收盘后执行）
  python cli.py status           查看模拟盘持仓与累计收益
"""

import argparse
import os
import sys

from stockai.config import load_config, dirs
from stockai.data import load_universe
from stockai.engine import run_backtest, save_backtest
from stockai.report import print_report, recent_trades
from stockai.paper import run_paper, load_state, print_paper


def cmd_fetch(cfg, args):
    print("更新行情缓存...")
    uni = load_universe(cfg, refresh=True)
    print(f"完成，共 {len(uni)} 只标的")


def cmd_backtest(cfg, args):
    res = run_backtest(cfg, refresh=args.refresh)
    print_report(res)
    summary = save_backtest(res)
    print(f"  结果已保存至 reports/（期末净值 {summary['final_nav']:,.2f}，"
          f"成交 {summary['trades']} 笔）\n")
    t = recent_trades(res["trades"], 8)
    if len(t):
        cols = [c for c in ["date", "code", "name", "action", "price",
                            "shares", "reason", "pnl"] if c in t.columns]
        print("  最近成交：")
        print(t[cols].to_string(index=False))
        print()


def cmd_paper(cfg, args):
    run_paper(cfg, refresh=args.refresh)


def cmd_status(cfg, args):
    st = load_state(cfg)
    if st.get("last_date"):
        print_paper(st)
    else:
        print("模拟盘尚未运行，先执行：python cli.py paper")
    eqf = os.path.join(dirs()["state"], "equity.csv")
    if os.path.exists(eqf):
        import pandas as pd
        eq = pd.read_csv(eqf)
        print(f"  净值记录 {len(eq)} 条，最近：")
        print(eq.tail(5).to_string(index=False))
        print()


def main():
    p = argparse.ArgumentParser(description="AI 股票分析 / 回测 / 模拟盘")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("fetch", help="更新行情缓存")
    a.add_argument("--config")
    a.set_defaults(func=cmd_fetch)

    b = sub.add_parser("backtest", help="跑回测")
    b.add_argument("--config")
    b.add_argument("--refresh", action="store_true", help="强制重拉行情")
    b.set_defaults(func=cmd_backtest)

    c = sub.add_parser("paper", help="跑一次模拟盘")
    c.add_argument("--config")
    c.add_argument("--refresh", action="store_true", help="强制重拉行情")
    c.set_defaults(func=cmd_paper)

    d = sub.add_parser("status", help="查看模拟盘状态")
    d.add_argument("--config")
    d.set_defaults(func=cmd_status)

    args = p.parse_args()
    cfg = load_config(args.config)
    try:
        args.func(cfg, args)
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as ex:
        print(f"错误：{ex}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
