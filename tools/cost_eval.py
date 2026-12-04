"""Compute a measured cost/benefit picture from recorded artefacts.

Inputs are real files produced by the project:
- reports/cost-probe.json       : API usage returned by DeepSeek for a 3-symbol probe
- reports/v2-final-run.json     : model metrics and sample text-evidence rows
- data/derived/<run>/sentiment/llm_sentiment.parquet : full 248-record text-evidence ledger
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
PRODUCT_CSV = ROOT / "v2" / "docs" / "reports" / "ppt-data" / "product_economics.csv"

# Internal rollout gates for a personal research account, not return guarantees.
COST_GATE = 0.15
DRAWDOWN_GATE = 0.35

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


def annual_trading_cost(payload: dict, capital: float) -> tuple[float, float]:
    curve = {
        pd.Timestamp(key): capital * float(value)
        for key, value in payload["curves"]["rank_R8.5"].items()
    }
    dates = sorted(curve)
    rebalances = payload["rebalances"]["rank_R8.5"]
    total_fee = 0.0
    for item in rebalances:
        day = pd.Timestamp(item["date"])
        before = [date for date in dates if date <= day]
        post_fee_equity = curve[before[-1]] if before else capital
        cost_rate = float(item["cost"])
        pre_fee_equity = (
            post_fee_equity / (1.0 - cost_rate)
            if cost_rate < 1.0
            else post_fee_equity
        )
        total_fee += pre_fee_equity - post_fee_equity
    row = next(
        item for item in payload["table"] if abs(float(item["risk"]) - 8.5) < 1e-9
    )
    years = float(row["years"])
    return total_fee, total_fee / years if years else 0.0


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

    plan_specs = (
        (10_000, "成本下限测试", "reports/cost-plan-cap10k.json"),
        (30_000, "小资金压力测试", "reports/cost-plan-cap30k.json"),
        (50_000, "个人实盘试点", "reports/v2-final-backtest-lots-50k.json"),
        (100_000, "规模放大测试", "reports/cost-plan-cap100k.json"),
        (300_000, "规模化验证", "reports/cost-plan-cap300k.json"),
        (1_000_000, "容量上限测试", "reports/cost-sens-cap1m.json"),
    )
    plan_scenarios = []
    for capital, label, source in plan_specs:
        payload = load_json(ROOT / source)
        row = next(
            item for item in payload["table"] if abs(float(item["risk"]) - 8.5) < 1e-9
        )
        total_fee, annual_fee = annual_trading_cost(payload, capital)
        avg_positions = float(row["avg_positions"])
        annual_reports = int(round(avg_positions * 12))
        annual_api = per_report["peak"] * annual_reports
        net_excess = capital * float(row["excess_annual_return"])
        gross_excess = net_excess + annual_fee
        total_direct_cost = annual_fee + annual_api
        cost_share = total_direct_cost / gross_excess if gross_excess > 0 else None
        cost_gate_pass = cost_share is not None and cost_share <= COST_GATE
        drawdown_gate_pass = abs(float(row["max_drawdown"])) <= DRAWDOWN_GATE
        historical_gate_pass = cost_gate_pass and drawdown_gate_pass

        if not historical_gate_pass or capital <= 30_000:
            stage = "P0 纸面验证"
            decision = "暂缓实盘，先完成纸面跟踪"
        elif capital <= 50_000:
            stage = "P1 小资金试点"
            decision = "进入 6 个月单账户试点"
        elif capital <= 300_000:
            stage = "P2 规模验证"
            decision = "通过 P1 后分阶段扩仓"
        else:
            stage = "P3 容量验证"
            decision = "先做流动性与冲击成本测试"

        failed_gates = []
        if not cost_gate_pass:
            failed_gates.append(
                f"成本占毛超额收益 {cost_share * 100:.1f}%，高于 {COST_GATE * 100:.0f}% 门槛"
            )
        if not drawdown_gate_pass:
            failed_gates.append(
                f"历史最大回撤 {abs(float(row['max_drawdown'])) * 100:.1f}%，超过 {DRAWDOWN_GATE * 100:.0f}% 参考线"
            )
        gate_reason = "；".join(failed_gates) if failed_gates else "成本与回撤均通过历史治理门槛"

        net_excess_after_cost = gross_excess - total_direct_cost
        plan_scenarios.append(
            {
                "label": label,
                "source": source,
                "capital_cny": capital,
                "avg_positions": avg_positions,
                "annual_return_pct": round(float(row["annual_return"]) * 100, 2),
                "excess_annual_return_pct": round(
                    float(row["excess_annual_return"]) * 100, 2
                ),
                "max_drawdown_pct": round(float(row["max_drawdown"]) * 100, 2),
                "annual_trading_cost_cny": round(annual_fee, 2),
                "annual_api_cost_cny": round(annual_api, 2),
                "annual_total_cost_cny": round(total_direct_cost, 2),
                "annual_gross_excess_cny": round(gross_excess, 2),
                "annual_net_excess_cny": round(gross_excess - total_direct_cost, 2),
                "annual_net_excess_pct": round(net_excess_after_cost / capital * 100, 2),
                "monthly_total_cost_cny": round(total_direct_cost / 12, 2),
                "annual_net_excess_per_10k_cny": round(
                    net_excess_after_cost / capital * 10_000, 2
                ),
                "benefit_cost_ratio": round(gross_excess / total_direct_cost, 2)
                if total_direct_cost > 0 else None,
                "cost_share_of_gross_excess_pct": round(cost_share * 100, 2)
                if cost_share is not None else None,
                "required_gross_excess_pct": round(total_direct_cost / capital * 100, 2),
                "cost_gate_pass": cost_gate_pass,
                "drawdown_gate_pass": drawdown_gate_pass,
                "historical_gate_pass": historical_gate_pass,
                "gate_reason": gate_reason,
                "stage": stage,
                "decision": decision,
            }
        )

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
            "note": "The favorable-evidence bias never fires (0 favorable verdicts); the risk-evidence bias only lowers stocks ranked 34-533, far outside the top 8.",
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
        "product_planning": {
            "target_segment": "有独立交易账户、希望以低固定成本运行量化研究的个人投资者",
            "planning_scope": "单账户年度直接成本、超额收益与规模化边界；收益均为历史样本外模拟",
            "gate_thresholds": {
                "cost_share_of_gross_excess_pct": COST_GATE * 100,
                "max_drawdown_pct": DRAWDOWN_GATE * 100,
                "note": "内部上线治理门槛，不是未来收益或回撤保证。",
            },
            "scenarios": plan_scenarios,
            "rollout": [
                {
                    "stage": "P0 纸面验证",
                    "capital": "1-3 万元",
                    "action": "运行 3 个月纸面组合，核对成交、滑点和报告可用性，不投入真实资金。",
                    "gate": "直接成本占毛超额收益不高于 15%，且回撤不超过 35%。",
                },
                {
                    "stage": "P1 小资金试点",
                    "capital": "5 万元",
                    "action": "单账户、固定 8 只、按月调仓，连续运行 6 个月并记录真实成交偏差。",
                    "gate": "成本占比不高于 15%，滚动最大回撤不超过 35%，无执行规则漂移。",
                },
                {
                    "stage": "P2 规模验证",
                    "capital": "10-30 万元",
                    "action": "通过 P1 后逐步扩仓，单独跟踪整数手、换手率和单票容量。",
                    "gate": "连续两个季度成本占比不高于 15%，收益与回测跟踪误差可控。",
                },
                {
                    "stage": "P3 容量验证",
                    "capital": "100 万元及以上",
                    "action": "先做流动性和滑点压力测试，再决定是否扩仓。",
                    "gate": "成本增加不显著侵蚀超额收益，且回撤仍在风险预算内。",
                },
            ],
            "decision_rule": "阶段门槛是上线治理建议，不是历史收益保证；任何扩仓都必须先通过样本外与实盘偏差检查。",
        },
        "fee_rows": fee_rows,
    }
    PRODUCT_CSV.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(plan_scenarios).to_csv(PRODUCT_CSV, index=False, encoding="utf-8-sig")
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("api", "timing", "trading", "ai_bias", "ratios")}, ensure_ascii=False, indent=2, default=str))
    print(json.dumps(result["product_planning"], ensure_ascii=False, indent=2, default=str))
    print(f"written: {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
