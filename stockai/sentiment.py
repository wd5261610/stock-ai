"""LLM 新闻情绪分析（可选模块）。

默认关闭。启用需在 config.json 中设置 sentiment.enabled=true，
并通过环境变量提供 API Key（OpenAI 兼容接口，如 DeepSeek）。

回测默认不使用该模块（避免历史新闻不可得与调用成本），
仅在模拟盘 / 实盘当日决策时启用。
"""

import json
import os
import urllib.request

import akshare as ak


def _fetch_news(code, limit=10):
    try:
        df = ak.stock_news_em(symbol=code)
        if df is None or df.empty:
            return []
        col = "新闻标题" if "新闻标题" in df.columns else df.columns[1]
        return [str(x) for x in df[col].head(limit).tolist()]
    except Exception:
        return []


def _ask_llm(texts, cfg):
    key = os.environ.get(cfg.get("api_key_env", "STOCKAI_LLM_KEY"), "")
    if not key:
        return None
    prompt = (
        "你是 A 股分析师。阅读下列新闻标题，判断对该股票的短期（1-5 个交易日）影响。"
        "只输出 JSON：{\"score\": 0-100 的整数, \"reason\": \"不超过30字的中文理由\"}。"
        "0=极利空，50=中性，100=极利好。\n\n" + "\n".join(f"- {t}" for t in texts)
    )
    body = json.dumps({
        "model": cfg.get("model", "deepseek-chat"),
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
    }).encode()
    req = urllib.request.Request(
        cfg.get("base_url", "https://api.deepseek.com/v1").rstrip("/") + "/chat/completions",
        data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
        content = data["choices"][0]["message"]["content"].strip()
        content = content.replace("```json", "").replace("```", "").strip()
        obj = json.loads(content)
        return int(obj.get("score", 50)), obj.get("reason", "")
    except Exception:
        return None


def news_sentiment(code, cfg):
    """返回 (score, reason)，score 为 -1 ~ 1；不可用时返回 (0, '未启用')。"""
    scfg = cfg.get("sentiment", {})
    if not scfg.get("enabled"):
        return 0.0, "未启用"
    texts = _fetch_news(code, int(scfg.get("max_news", 10)))
    if not texts:
        return 0.0, "无新闻"
    out = _ask_llm(texts, scfg)
    if not out:
        return 0.0, "LLM 不可用"
    score, reason = out
    return (score - 50) / 50.0, reason
