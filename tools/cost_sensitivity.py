"""汇总交易成本假设的敏感性回测结果。

每个场景都是一次真实回测（复用 reports/v2-final-scores-h2.csv 分数缓存），
输出 reports/cost-sensitivity.json，供成本收益报告与 PPT 交接引用。

单独运行单个场景：
  python v2/cli.py backtest --horizon 2 --risks 8.5 --modes rank --seeds 1 \
      --capital 50000 --neutral-style --score-cache reports/v2-final-scores-h2.csv \
      --slippage 0.002 --out reports/cost-sens-slip2.json
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"

SCENARIOS = [
    ("base", "基准：佣金万 2 + 最低 5 元 + 印花税千 1 + 滑点千 1", "cost-sens-base.json"),
    ("slippage_0", "零滑点（流动性完全充足）", "cost-sens-slip0.json"),
    ("slippage_2x", "滑点翻倍到千 2", "cost-sens-slip2.json"),
    ("no_commission", "零佣金并取消 5 元最低佣金", "cost-sens-nocomm.json"),
    ("no_lots", "关闭 100 股整手（连续权重）", "cost-sens-nolots.json"),
    ("capital_1m", "100 万账户（8.5 档恢复默认 9 只）", "cost-sens-cap1m.json"),
]

CAPITAL = {"capital_1m": 1_000_000.0}


def load(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    import re

    text = re.sub(r"([:\[,]\s*)(-?Infinity|NaN)(?=\s*[,}\]])", r"\1null", text)
    return json.loads(text)


def scenario_stats(payload: dict, capital: float) -> dict:
    row = next(r for r in payload["table"] if abs(float(r["risk"]) - 8.5) < 1e-9)
    curve = {k: capital * float(v) for k, v in payload["curves"]["rank_R8.5"].items()}
    dates = sorted(curve)
    fees = 0.0
    for item in payload["rebalances"]["rank_R8.5"]:
        day = item["date"]
        before = [d for d in dates if d <= day]
        post = curve[before[-1]] if before else capital
        rate = float(item["cost"])
        pre = post / (1.0 - rate) if rate < 1.0 else post
        fees += pre - post
    final = curve[dates[-1]]
    net = final - capital
    return {
        "annual_return_pct": round(float(row["annual_return"]) * 100, 2),
        "sharpe": round(float(row["sharpe"]), 2),
        "max_drawdown_pct": round(float(row["max_drawdown"]) * 100, 2),
        "cost_drag_annual_pct": round(float(row["cost_drag_annual"]) * 100, 2),
        "annual_turnover": round(float(row["annual_turnover"]), 2),
        "avg_positions": float(row["avg_positions"]),
        "fees_cny": round(fees, 2),
        "final_equity_cny": round(final, 2),
        "net_profit_cny": round(net, 2),
    }


def main() -> int:
    results = []
    for key, label, filename in SCENARIOS:
        path = REPORTS / filename
        if not path.exists():
            print(f"skip {key}: {path.name} missing")
            continue
        stats = scenario_stats(load(path), CAPITAL.get(key, 50_000.0))
        results.append(
            {"key": key, "label": label, "source": f"reports/{filename}", **stats}
        )

    if not results:
        print("没有可汇总的场景")
        return 1

    base = next((r for r in results if r["key"] == "base"), results[0])
    for row in results:
        row["delta_vs_base_pp"] = round(row["annual_return_pct"] - base["annual_return_pct"], 2)

    payload = {
        "note": "同一份分数缓存、同一回测代码，只改变成本假设或资金规模；收益为历史模拟。",
        "baseline_cost_model": {
            "commission_rate": 0.0002,
            "min_commission_cny": 5.0,
            "stamp_tax_rate": 0.001,
            "transfer_fee_rate": 0.00001,
            "slippage_rate": 0.001,
        },
        "scenarios": results,
    }
    out = REPORTS / "cost-sensitivity.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    for row in results:
        print(
            f"{row['key']:14s} 年化 {row['annual_return_pct']:6.2f}%  "
            f"拖累 {row['cost_drag_annual_pct']:4.2f}%  "
            f"费用 {row['fees_cny']:10.2f}  "
            f"期末 {row['final_equity_cny']:12.2f}"
        )
    print(f"written: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
