"""Compute a measured cost/benefit picture from recorded artefacts.

Inputs are real files produced by the project:
- reports/cost-probe.json       : API usage returned by DeepSeek for a 3-symbol probe
- reports/v2-final-run.json     : model metrics and sample sentiment rows
- data/derived/<run>/sentiment/llm_sentiment.parquet : full 248-record sentiment ledger
- reports/v2-final-backtest-lots-50k.json : lot-aware 50k backtest with per-rebalance costs

Outputs: reports/cost-benefit.json and a printed summary.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RUN_ID = "RAW-20261110-225213-E359DC"
OUT = ROOT / "reports" / "cost-benefit.json"

# Official DeepSeek pricing page (2026), CNY per 1M tokens, deepseek-flash tier.
PRICE = {
    "peak": {"input_miss": 2.0, "output": 8.0},
    "idle": {"input_miss": 1.0, "output": 4.0},
}


def load_json(path: Path, tolerant: bool = False):
    text = path.read_text(encoding="utf-8")
    if tolerant:
        import re

        text = re.sub(r'([:\[,]\s*)(-?Infinity|NaN)(?=\s*[,}\]])', r'\1null', text)
    return json.loads(text)


def main() -> int:
    probe = load_json(ROOT / "reports" / "cost-probe.json")
    backtest = load_json(ROOT / "reports" / "v2-final-backtest-lots-50k.json")

    ledger = pd.read_parquet(
        ROOT / "data" / "derived" / RUN_ID / "sentiment" / "llm_sentiment.parquet"
    )
    ledger["report_chars"] = ledger["report"].fillna("").str.len()
    hist_reports = int(len(ledger))
    hist_avg_chars = float(ledger["report_chars"].mean())

    per_pair = []
    for row in probe["rows"]:
        report = row["report"]["usage"]
        verdict = row["verdict"]["usage"]
        per_pair.append(
            {
                "report_prompt": report["prompt_tokens"],
                "report_out": report["completion_tokens"],
                "verdict_prompt": verdict["prompt_tokens"],
                "verdict_out": verdict["completion_tokens"],
                "report_chars": row["report_chars"],
            }
        )
    probe_avg_chars = statistics.mean(p["report_chars"] for p in per_pair)
    ratio = hist_avg_chars / probe_avg_chars if probe_avg_chars else 1.0

    report_prompt = statistics.mean(p["report_prompt"] for p in per_pair)
    report_out = statistics.mean(p["report_out"] for p in per_pair)
    verdict_overhead = statistics.mean(
        p["verdict_prompt"] - p["report_out"] for p in per_pair
    )
    verdict_out = statistics.mean(p["verdict_out"] for p in per_pair)

    est = {
        "prompt": (report_prompt + report_out * ratio + verdict_overhead) * hist_reports,
        "completion": (report_out + verdict_out) * ratio * hist_reports,
    }

    def cost(tokens: dict, tier: str) -> float:
        price = PRICE[tier]
        return (
            tokens["prompt"] * price["input_miss"] + tokens["completion"] * price["output"]
        ) / 1_000_000

    api_cost = {tier: round(cost(est, tier), 4) for tier in PRICE}
    per_report = {tier: round(cost(est, tier) / hist_reports, 5) for tier in PRICE}

    # Trading cost in CNY: apply each rebalance cost fraction to equity just before it.
    # Curves are normalised net value (1.0 = initial capital); convert to CNY.
    capital = 50_000.0
    curve = {
        pd.Timestamp(k): capital * float(v)
        for k, v in backtest["curves"]["rank_R8.5"].items()
    }
    dates = sorted(curve)
    rebalances = backtest["rebalances"]["rank_R8.5"]
    fees = 0.0
    fee_rows = []
    final_equity = curve[dates[-1]]
    for item in rebalances:
        day = pd.Timestamp(item["date"])
        before = [d for d in dates if d <= day]
        post_fee_equity = curve[before[-1]] if before else capital
        cost_rate = float(item["cost"])
        # The backtest curve is post-cost. Recover the equity used by the trade
        # cost function before solving `post = pre * (1 - cost_rate)`.
        pre_fee_equity = post_fee_equity / (1.0 - cost_rate) if cost_rate < 1.0 else post_fee_equity
        fee = pre_fee_equity - post_fee_equity
        fees += fee
        fee_rows.append(
            {
                "date": item["date"],
                "pre_fee_equity": round(pre_fee_equity, 2),
                "post_fee_equity": round(post_fee_equity, 2),
                "cost_rate": item["cost"],
                "fee_cny": round(fee, 2),
            }
        )
    net_profit = final_equity - 50_000.0
    gross_profit = net_profit + fees
    years = float(backtest["table"][2]["years"])
    benchmark_annual = float(backtest["table"][2]["benchmark_annual_return"])
    benchmark_final = 50_000.0 * (1 + benchmark_annual) ** years
    excess_profit = final_equity - benchmark_final

    # Year-end net P&L in CNY.
    yearly = []
    for year in sorted({d.year for d in dates}):
        year_days = [d for d in dates if d.year == year]
        if not year_days:
            continue
        end = curve[year_days[-1]]
        prev = [d for d in dates if d.year < year]
        start = curve[prev[-1]] if prev else capital
        yearly.append({"year": str(year), "start": round(start, 2), "end": round(end, 2), "pnl": round(end - start, 2)})

    api_total = api_cost["peak"]
    total_cost = api_total + fees
    net_profit_after_all_costs = net_profit - api_total
    excess_profit_after_all_costs = excess_profit - api_total
    timing = load_json(ROOT / "reports" / "cost-probe-timing.json")
    bias0 = load_json(ROOT / "reports" / "cost-probe-bias0.json")
    official = backtest
    paid_fees = [row["fee_cny"] for row in fee_rows if row["fee_cny"] > 0]
    probe_cost = (
        probe["summary"]["prompt_cache_miss_tokens"] * PRICE["peak"]["input_miss"]
        + probe["summary"]["completion_tokens"] * PRICE["peak"]["output"]
    ) / 1_000_000

    def row85(payload: dict) -> dict:
        row = next(r for r in payload["table"] if abs(float(r["risk"]) - 8.5) < 1e-9)
        nav = float(sorted(payload["curves"]["rank_R8.5"].items())[-1][1])
        return {
            "annual_return": row["annual_return"],
            "max_drawdown": row["max_drawdown"],
            "sharpe": row["sharpe"],
            "final_nav": nav,
            "final_cny": round(nav * capital, 2),
        }

    official85 = row85(official)
    bias085 = row85(bias0)
    reach = pd.read_csv(ROOT / "v2" / "docs" / "reports" / "ppt-data" / "ai_bias_reach.csv")

    result = {
        "timing": timing,
        "ai_bias": {
            "with_bias_1_5pp": official85,
            "without_bias": bias085,
            "delta_annual_return_pp": round(
                (official85["annual_return"] - bias085["annual_return"]) * 100, 6
            ),
            "delta_final_cny": round(official85["final_cny"] - bias085["final_cny"], 2),
            "reach_dates": int(len(reach)),
            "best_rank_min": int(reach["best_rank"].min()),
            "best_rank_max": int(reach["best_rank"].max()),
            "required_bias_min_pp": float(reach["required_bias_pp"].min()),
            "required_bias_max_pp": float(reach["required_bias_pp"].max()),
            "configured_bias_pp": 1.5,
            "positive_records": 0,
            "note": "Positive bias never fires (0 positive verdicts); negative bias only demotes stocks ranked 34-533, far outside top 8.",
        },
        "run_id": RUN_ID,
        "api": {
            "probe": probe["summary"],
            "hist_reports": hist_reports,
            "hist_avg_report_chars": round(hist_avg_chars, 1),
            "probe_avg_report_chars": round(probe_avg_chars, 1),
            "length_ratio": round(ratio, 3),
            "est_prompt_tokens": round(est["prompt"]),
            "est_completion_tokens": round(est["completion"]),
            "cost_peak_cny": api_cost["peak"],
            "cost_idle_cny": api_cost["idle"],
            "per_report_peak_cny": per_report["peak"],
            "per_report_idle_cny": per_report["idle"],
        },
        "trading": {
            "years": years,
            "final_equity": round(final_equity, 2),
            "net_profit": round(net_profit, 2),
            "gross_profit": round(gross_profit, 2),
            "net_profit_after_all_costs": round(net_profit_after_all_costs, 2),
            "fees_cny": round(fees, 2),
            "fee_share_of_gross": round(fees / gross_profit, 4) if gross_profit else None,
            "fee_drag_annual": backtest["table"][2]["cost_drag_annual"],
            "annual_turnover": backtest["table"][2]["annual_turnover"],
            "rebalances": len(rebalances),
            "paid_rebalances": len(paid_fees),
            "avg_fee_cny": round(statistics.mean(paid_fees), 2) if paid_fees else 0.0,
            "median_fee_cny": round(statistics.median(paid_fees), 2) if paid_fees else 0.0,
            "max_fee_cny": round(max(paid_fees), 2) if paid_fees else 0.0,
            "annual_fee_cny": round(fees / years, 2) if years else None,
            "yearly": yearly,
            "benchmark_final": round(benchmark_final, 2),
            "excess_profit": round(excess_profit, 2),
            "excess_profit_after_all_costs": round(excess_profit_after_all_costs, 2),
        },
        "ratios": {
            "api_share_of_net_profit": round(api_total / net_profit, 6) if net_profit else None,
            "api_share_of_gross_profit": round(api_total / gross_profit, 6) if gross_profit else None,
            "trading_share_of_gross_profit": round(fees / gross_profit, 4) if gross_profit else None,
            "total_cost_share_of_net_profit": round(total_cost / net_profit, 4) if net_profit else None,
            "profit_per_api_yuan": round(net_profit / api_total, 1) if api_total else None,
            "api_probe_cost_cny": round(probe_cost, 6),
            "net_profit_to_total_cost": round(net_profit / total_cost, 2) if total_cost else None,
            "trading_to_api_multiple": round(fees / api_total, 1) if api_total else None,
            "api_price_multiple_to_1pct_net_profit": round(
                0.01 * net_profit / api_total, 1
            ) if api_total and net_profit > 0 else None,
            "excess_profit_to_total_cost": round(
                excess_profit_after_all_costs / total_cost, 2
            ) if total_cost and excess_profit_after_all_costs > 0 else None,
            "api_share_of_excess_profit": round(
                api_total / excess_profit_after_all_costs, 6
            ) if excess_profit_after_all_costs > 0 else None,
        },
        "fee_rows": fee_rows,
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("api", "timing", "trading", "ai_bias", "ratios")}, ensure_ascii=False, indent=2, default=str))
    print(f"written: {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
