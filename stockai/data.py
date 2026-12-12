"""行情数据层：通过 akshare 拉取 A 股 / ETF 日线，并缓存到本地 CSV。"""

import os
import time

import akshare as ak
import pandas as pd

from .config import dirs

STD = ["date", "open", "high", "low", "close", "volume", "amount", "pct_chg"]

_RENAME = {
    "日期": "date", "开盘": "open", "收盘": "close", "最高": "high", "最低": "low",
    "成交量": "volume", "成交额": "amount", "涨跌幅": "pct_chg", "换手率": "turnover",
    "振幅": "amplitude", "涨跌额": "chg",
}


def _normalize(df):
    df = df.rename(columns=_RENAME)
    for c in STD:
        if c not in df.columns:
            df[c] = 0.0
    df = df[STD].copy()
    df["date"] = pd.to_datetime(df["date"])
    for c in STD[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["date", "close"]).sort_values("date").reset_index(drop=True)
    # 新浪/腾讯接口不返回涨跌幅，自行补算（涨跌停判断依赖该列）
    if len(df) and float(df["pct_chg"].abs().sum()) == 0.0:
        df["pct_chg"] = df["close"].pct_change().fillna(0) * 100
    return df


def _sfx(code):
    return ("sh" if code[0] in "569" else "sz") + code


def _try_sina(code, typ, s, e):
    sym = _sfx(code)
    raw = (ak.fund_etf_hist_sina(symbol=sym) if typ == "etf"
           else ak.stock_zh_a_hist_sina(symbol=sym))
    df = _normalize(raw)
    mask = (df["date"] >= pd.Timestamp(s)) & (df["date"] <= pd.Timestamp(e))
    return df[mask].reset_index(drop=True)


def _try_tx(code, typ, s, e, adjust):
    raw = ak.stock_zh_a_hist_tx(symbol=_sfx(code), start_date=s,
                                end_date=e, adjust=adjust)
    return _normalize(raw)


def _try_em(code, typ, s, e, adjust):
    fn = ak.fund_etf_hist_em if typ == "etf" else ak.stock_zh_a_hist_em
    raw = fn(symbol=code, period="daily", start_date=s, end_date=e, adjust=adjust)
    return _normalize(raw)


def fetch_one(code, typ="stock", start="20200101", end=None, adjust="qfq", retries=2):
    """拉取单只标的日线，按 腾讯 → 新浪 → 东方财富 顺序自动回退。"""
    end = end or pd.Timestamp.today().strftime("%Y%m%d")
    s, e = str(start).replace("-", ""), str(end).replace("-", "")
    errors = []
    order = (["sina", "tx", "em"] if typ == "etf" else ["tx", "sina", "em"])
    for src in order:
        attempts = 1 if src == "em" else retries   # 东财限流严重，只试一次
        for i in range(attempts):
            try:
                if src == "sina":
                    df = _try_sina(code, typ, s, e)
                elif src == "tx":
                    df = _try_tx(code, typ, s, e, adjust)
                else:
                    df = _try_em(code, typ, s, e, adjust)
                if df is not None and len(df):
                    return df
                raise RuntimeError("返回为空")
            except Exception as ex:
                errors.append(f"{src}:{str(ex)[:60]}")
                time.sleep(1.0)
    raise RuntimeError(f"拉取 {code} 失败：" + "；".join(errors[-3:]))


def cache_path(code):
    return os.path.join(dirs()["data"], f"{code}.csv")


def load_history(code, typ="stock", start="20200101", end=None, refresh=False):
    """优先读本地缓存；缓存缺失或需要刷新时重新拉取。"""
    p = cache_path(code)
    today = pd.Timestamp.today().normalize()
    end_ts = pd.Timestamp(end) if end else today
    if end_ts > today:            # 结束日不能晚于今天
        end_ts = today
    if os.path.exists(p) and not refresh:
        try:
            df = pd.read_csv(p, parse_dates=["date"])
            if len(df) and df["date"].max() >= end_ts - pd.Timedelta(days=7):
                return df
        except Exception:
            pass
    df = fetch_one(code, typ=typ, start=start, end=end)
    df.to_csv(p, index=False)
    return df


def load_universe(cfg, start=None, end=None, refresh=False, log=print):
    """加载股票池全部标的，返回 {code: (name, DataFrame)}。"""
    bt = cfg.get("backtest", {})
    start = start or bt.get("start", "20200101")
    end = end or bt.get("end")
    out = {}
    for item in cfg["watchlist"]:
        code, typ = item["code"], item.get("type", "stock")
        try:
            df = load_history(code, typ=typ, start=start, end=end, refresh=refresh)
            out[code] = (item.get("name", code), df)
            log(f"  [数据] {code} {item.get('name','')} {len(df)} 条 "
                f"{df['date'].min().date()} ~ {df['date'].max().date()}")
        except Exception as ex:
            log(f"  [跳过] {code} {item.get('name','')}：{ex}")
    return out
