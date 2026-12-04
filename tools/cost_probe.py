"""Measure real DeepSeek token usage for the report + verdict pipeline.

This is a cost probe, not a production run: it rebuilds the same facts used by
``v2/cli.py sentiment`` for a few symbols and records the API's own ``usage``
payload so the project can stop guessing at per-report cost.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for entry in (ROOT, ROOT / "v2"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from data_agent.news_client import fetch_symbol_intelligence  # noqa: E402
from research import panel as panel_mod  # noqa: E402
from research import sentiment as sentiment_mod  # noqa: E402

RUN_ID = "RAW-20261110-225213-E359DC"
SYMBOLS = ["600519", "301020", "000651"]
OUT = ROOT / "reports" / "cost-probe.json"


def quote_from_panel(panels, stamp, symbol: str) -> dict:
    close = panels.close.loc[:stamp, symbol]
    returns = close.pct_change(fill_method=None)
    amount = panels.amount.loc[:stamp, symbol]
    turnover = panels.turnover.loc[:stamp, symbol] if symbol in panels.turnover.columns else pd.Series(dtype=float)
    change = panels.change_pct.loc[stamp, symbol] if stamp in panels.change_pct.index else float("nan")
    values = {
        "收盘价": close.iloc[-1] if len(close) else None,
        "当日涨跌幅%": change,
        "20日收益%": (close.iloc[-1] / close.iloc[-21] - 1.0) * 100 if len(close) >= 21 else None,
        "60日收益%": (close.iloc[-1] / close.iloc[-61] - 1.0) * 100 if len(close) >= 61 else None,
        "20日年化波动%": returns.tail(20).std() * (252 ** 0.5) * 100 if returns.tail(20).notna().sum() >= 10 else None,
        "60日最大回撤%": (close / close.rolling(60, min_periods=20).max() - 1.0).iloc[-1] * 100 if len(close) >= 20 else None,
        "20日均成交额(亿)": amount.tail(20).mean() / 1e8 if amount.tail(20).notna().any() else None,
        "换手率%": turnover.iloc[-1] if len(turnover) else None,
        "行业": str(panels.meta.loc[symbol, "industry"]) if symbol in panels.meta.index else None,
    }
    clean = {}
    for key, value in values.items():
        if key == "行业":
            clean[key] = value
        elif value is not None and not pd.isna(value):
            clean[key] = round(float(value), 2)
    return clean


def call_with_usage(client: sentiment_mod.ChatClient, system: str, user: str, max_tokens: int) -> dict:
    payload = {
        "model": client.model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.0,
        "max_tokens": max_tokens,
        "stream": False,
    }
    request = urllib.request.Request(
        client.endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {client.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    opener = urllib.request.build_opener()
    if client.proxy:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": client.proxy, "https": client.proxy})
        )
    started = time.perf_counter()
    with opener.open(request, timeout=client.timeout) as response:
        body = json.loads(response.read().decode("utf-8"))
    elapsed = time.perf_counter() - started
    choice = (body.get("choices") or [{}])[0]
    content = str((choice.get("message") or {}).get("content") or "").strip()
    return {
        "model_served": body.get("model") or client.model,
        "usage": body.get("usage") or {},
        "content": content,
        "elapsed_sec": round(elapsed, 2),
    }


def main() -> int:
    sentiment_mod._load_dotenv()
    client = sentiment_mod.ChatClient()
    if not client.available:
        print("DEEPSEEK_API_KEY is not configured")
        return 1

    panels = panel_mod.load_snapshot(RUN_ID)
    stamp = pd.Timestamp(panels.dates.max())
    rows = []
    for symbol in SYMBOLS:
        if symbol not in panels.symbols:
            print(f"skip {symbol}: not in snapshot")
            continue
        name = str(panels.meta.loc[symbol, "name"]) if symbol in panels.meta.index else symbol
        intelligence = {"news": [], "announcements": []}
        try:
            intelligence = fetch_symbol_intelligence(name, symbol)
        except Exception as exc:  # noqa: BLE001
            print(f"{symbol} intelligence fetch failed: {exc}")
        facts = sentiment_mod.build_facts(
            symbol,
            name,
            quote=quote_from_panel(panels, stamp, symbol),
            intelligence=intelligence,
            as_of=stamp,
        )
        report_call = call_with_usage(client, sentiment_mod.REPORT_SYSTEM, facts, 700)
        verdict_call = call_with_usage(
            client,
            sentiment_mod.VERDICT_SYSTEM,
            report_call["content"][:6000],
            200,
        )
        rows.append(
            {
                "symbol": symbol,
                "name": name,
                "as_of": str(stamp.date()),
                "facts_chars": len(facts),
                "report_chars": len(report_call["content"]),
                "report": report_call,
                "verdict": verdict_call,
            }
        )
        usage_a = report_call["usage"]
        usage_b = verdict_call["usage"]
        print(
            f"{symbol} {name}: "
            f"report in/out={usage_a.get('prompt_tokens')}/{usage_a.get('completion_tokens')} "
            f"({report_call['elapsed_sec']}s); "
            f"verdict in/out={usage_b.get('prompt_tokens')}/{usage_b.get('completion_tokens')} "
            f"({verdict_call['elapsed_sec']}s); served={report_call['model_served']}"
        )

    def total(key: str) -> int:
        value = 0
        for row in rows:
            for stage in ("report", "verdict"):
                value += int(row[stage]["usage"].get(key) or 0)
        return value

    summary = {
        "run_id": RUN_ID,
        "as_of": str(stamp.date()),
        "requested_model": client.model,
        "base_url": client.base_url,
        "probed_at": pd.Timestamp.now().isoformat(timespec="seconds"),
        "symbols": len(rows),
        "api_calls": len(rows) * 2,
        "prompt_tokens": total("prompt_tokens"),
        "completion_tokens": total("completion_tokens"),
        "total_tokens": total("total_tokens"),
        "prompt_cache_hit_tokens": total("prompt_cache_hit_tokens"),
        "prompt_cache_miss_tokens": total("prompt_cache_miss_tokens"),
        "cache_hit_rate": round(total("prompt_cache_hit_tokens") / max(1, total("prompt_tokens")), 4),
        "avg_report_seconds": round(sum(r["report"]["elapsed_sec"] for r in rows) / max(1, len(rows)), 2),
        "avg_verdict_seconds": round(sum(r["verdict"]["elapsed_sec"] for r in rows) / max(1, len(rows)), 2),
    }
    payload = {"summary": summary, "rows": rows}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"written: {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
