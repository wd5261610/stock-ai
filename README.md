# Stock AI

**English** | [简体中文](#简体中文)

A research toolkit for **A-share analysis, backtesting, and paper trading**. It pulls real market data, scores each symbol with technical indicators, multi-factor signals, a gradient-boosting model, and optional LLM news sentiment, then trades a simulated account under realistic A-share rules.

**No live trading.** This project never places real orders. It is for research only and is **not investment advice**.

## Features

- **Market data with fallback** — Tencent → Sina → Eastmoney, with local CSV caching and incremental refresh. Handles the frequent Eastmoney rate-limiting.
- **Four signal sources** — technical indicators (MA / MACD / RSI / Bollinger / ATR / volume ratio), multi-factor scoring (momentum, low volatility, trend strength), a gradient-boosting classifier predicting 5-day direction, and optional LLM news sentiment.
- **Realistic backtest engine** — T+1 settlement, no buying at limit-up / no selling at limit-down, commission (0.025%, min ¥5), stamp duty on sells (0.1%), transfer fee, next-day-open execution.
- **Paper trading** — persistent portfolio state, trade log, and equity curve, plus a cron entry point.
- **Out-of-sample validation** — tune parameters on 2023-2025, validate on 2026 without touching those parameters.

## Quick Start

Requires Python 3.10+.

```bash
git clone git@github.com:wd5261610/stock-ai.git
cd stock-ai

python3 -m venv venv
./venv/bin/pip install -r requirements.txt

./venv/bin/python cli.py fetch        # download market data
./venv/bin/python cli.py backtest     # run backtest
./venv/bin/python cli.py paper        # run one paper-trading day
./venv/bin/python cli.py status       # show positions and P&L
```

## Commands

| Command | Description |
|---|---|
| `cli.py fetch` | Refresh the market-data cache |
| `cli.py backtest` | Backtest over the configured range and print metrics |
| `cli.py backtest --refresh` | Force re-download before backtesting |
| `cli.py paper` | Run one paper-trading session using the latest close |
| `cli.py status` | Show current positions, cash, and cumulative return |
| `scripts/validate.py` | Parameter scan in-sample plus out-of-sample validation |

Backtest output is written to `reports/` (equity curve, trades, summary). Paper-trading state lives in `state/`.

## Configuration

Everything is in `config.json`:

| Key | Meaning |
|---|---|
| `watchlist` | Symbols to track; each has `code`, `name`, `type` (`stock` or `etf`) |
| `initial_cash` | Starting capital, default ¥100,000 |
| `max_positions` / `position_weight` | Position limit and per-symbol weight |
| `stop_loss` / `take_profit` | Exit rules, default -8% / +25% |
| `strategy.buy_threshold` | Minimum combined score to open a position |
| `strategy.sell_threshold` | Score below which a position is closed |
| `strategy.trend_filter` / `trend_ma` | Only buy when price is above the given moving average |
| `strategy.*_weight` | Weights of technical / factor / ML / sentiment scores |
| `sentiment.enabled` | Enable LLM news sentiment (off by default) |

To enable LLM sentiment, set `sentiment.enabled` to `true` and export an API key:

```bash
export STOCKAI_LLM_KEY=your_key_here
```

The provider is OpenAI-compatible; change `sentiment.base_url` and `sentiment.model` to match (DeepSeek works well).

## Scheduled Paper Trading

```bash
crontab -e
# Run after the A-share close on weekdays
30 15 * * 1-5 /home/www/stock-ai/run.sh >> /home/www/stock-ai/state/cron.log 2>&1
```

## Project Structure

```
.
├── cli.py                 # Command-line entry
├── config.json            # Watchlist, capital, risk, strategy parameters
├── requirements.txt
├── run.sh                 # Cron wrapper for paper trading
├── scripts/
│   └── validate.py        # In-sample scan + out-of-sample validation
└── stockai/
    ├── config.py          # Config loading and paths
    ├── data.py            # Market data with multi-source fallback and caching
    ├── indicators.py      # Technical indicators and technical score
    ├── factors.py         # Multi-factor scoring
    ├── ml.py              # Gradient-boosting model with rolling training
    ├── sentiment.py       # Optional LLM news sentiment
    ├── strategy.py        # Signal combination and trend filter
    ├── engine.py          # Backtest and order-matching engine
    ├── paper.py           # Paper trading with persistent state
    └── report.py          # Performance metrics and reporting
```

`data/`, `state/`, `reports/`, and `venv/` are git-ignored.

## Disclaimer

For research and education only. Past backtest results do not predict future returns. The maintainers make no claim of profitability. Do not trade real money based on this software.

## License

See [LICENSE](LICENSE).

---

<a id="简体中文"></a>

# Stock AI（A 股 AI 分析与回测系统）

[English](#stock-ai) | **简体中文**

一个 **A 股分析、回测与模拟盘**研究工具。它拉取真实行情，用技术指标、多因子、梯度提升树和可选的 LLM 新闻情绪为每只标的打分，再按真实 A 股规则撮合一个模拟账户。

**不接实盘，不会下真实订单。** 仅用于研究，**不构成投资建议**。

## 功能

- **多源行情自动回退**：腾讯 → 新浪 → 东方财富，本地 CSV 缓存与增量刷新，规避东财限流。
- **四路信号**：技术指标（MA/MACD/RSI/布林带/ATR/量比）、多因子（动量、低波动、趋势强度）、预测未来 5 日方向的梯度提升树、可选的 LLM 新闻情绪。
- **贴近实盘的回测引擎**：T+1、涨停不买/跌停不卖、佣金万 2.5（最低 5 元）、卖出印花税千 1、过户费、次日开盘价成交。
- **模拟盘**：持仓状态持久化、成交日志、净值曲线，附定时任务入口。
- **样本外验证**：2023-2025 调参，2026 年只做验证。

## 快速开始

需要 Python 3.10+。

```bash
git clone git@github.com:wd5261610/stock-ai.git
cd stock-ai

python3 -m venv venv
./venv/bin/pip install -r requirements.txt

./venv/bin/python cli.py fetch        # 下载行情
./venv/bin/python cli.py backtest     # 跑回测
./venv/bin/python cli.py paper        # 跑一次模拟盘
./venv/bin/python cli.py status       # 查看持仓与收益
```

## 命令

| 命令 | 说明 |
|---|---|
| `cli.py fetch` | 更新行情缓存 |
| `cli.py backtest` | 按配置区间回测并输出绩效 |
| `cli.py backtest --refresh` | 强制重拉行情后回测 |
| `cli.py paper` | 按最新收盘价跑一次模拟盘 |
| `cli.py status` | 查看当前持仓、现金与累计收益 |
| `scripts/validate.py` | 样本内参数扫描 + 样本外验证 |

回测结果写入 `reports/`（净值曲线、成交明细、汇总），模拟盘状态在 `state/`。

## 配置

全部集中在 `config.json`：

| 配置项 | 含义 |
|---|---|
| `watchlist` | 跟踪标的，含 `code`、`name`、`type`（`stock` 或 `etf`） |
| `initial_cash` | 初始资金，默认 10 万元 |
| `max_positions` / `position_weight` | 最大持仓数与单票仓位权重 |
| `stop_loss` / `take_profit` | 止损止盈，默认 -8% / +25% |
| `strategy.buy_threshold` | 开仓所需最低综合分 |
| `strategy.sell_threshold` | 综合分低于该值则平仓 |
| `strategy.trend_filter` / `trend_ma` | 仅在价格站上指定均线时开仓 |
| `strategy.*_weight` | 技术 / 因子 / ML / 情绪四路权重 |
| `sentiment.enabled` | 是否启用 LLM 情绪分析（默认关闭） |

启用情绪分析时，把 `sentiment.enabled` 设为 `true` 并导出 Key：

```bash
export STOCKAI_LLM_KEY=你的key
```

接口为 OpenAI 兼容格式，按服务商修改 `sentiment.base_url` 与 `sentiment.model`（DeepSeek 可用）。

## 定时模拟盘

```bash
crontab -e
# 工作日 A 股收盘后运行
30 15 * * 1-5 /home/www/stock-ai/run.sh >> /home/www/stock-ai/state/cron.log 2>&1
```

## 目录结构

```
.
├── cli.py                 # 命令行入口
├── config.json            # 股票池、资金、风控、策略参数
├── requirements.txt
├── run.sh                 # 定时任务包装
├── scripts/
│   └── validate.py        # 样本内扫描 + 样本外验证
└── stockai/
    ├── config.py          # 配置加载与路径
    ├── data.py            # 多源行情与缓存
    ├── indicators.py      # 技术指标与技术分
    ├── factors.py         # 多因子打分
    ├── ml.py              # 滚动训练的梯度提升树
    ├── sentiment.py       # 可选 LLM 情绪分析
    ├── strategy.py        # 信号合成与趋势过滤
    ├── engine.py          # 回测与撮合引擎
    ├── paper.py           # 模拟盘与状态持久化
    └── report.py          # 绩效统计与报告
```

`data/`、`state/`、`reports/`、`venv/` 已被 git 忽略。

## 免责声明

仅供研究与学习。历史回测结果不代表未来收益，本项目不承诺任何盈利。请勿依据本软件进行真实资金交易。

## 许可

见 [LICENSE](LICENSE)。
