#!/usr/bin/env bash
# 每日模拟盘任务：A 股收盘（15:00）后运行，抓当日行情并撮合。
# 用法：
#   手动执行     ./run.sh
#   定时任务     crontab -e 加入下面一行（工作日 15:30）
#   30 15 * * 1-5 /home/www/stock-ai/run.sh >> /home/www/stock-ai/state/cron.log 2>&1
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p state
echo "===== $(date '+%F %T') 模拟盘开始 ====="
./venv/bin/python cli.py paper "$@"
echo "===== $(date '+%F %T') 结束 ====="
