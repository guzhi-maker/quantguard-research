"""文本研判特征与可执行组合的回归测试。"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "v2"))

from config.settings import CostConfig  # noqa: E402
from research import portfolio as portfolio_mod  # noqa: E402
from research import sentiment as sentiment_mod  # noqa: E402


class FakeClient:
    available = True
    model = "fake-deepseek"

    def __init__(self):
        self.calls = []

    def complete(self, system, user, max_tokens=800, temperature=0.0):
        self.calls.append((system, user, temperature))
        if len(self.calls) == 1:
            return "经营改善；订单增长；原材料价格仍有不确定性。"
        return '{"verdict": "positive", "confidence": 0.9, "reason": "订单与经营改善"}'


def _record(as_of, symbol, verdict, confidence=0.9):
    return sentiment_mod.SentimentRecord(
        as_of=str(pd.Timestamp(as_of).date()),
        symbol=symbol,
        name=symbol,
        verdict=verdict,
        indicator=1 if verdict == "positive" and confidence >= 0.5 else 0,
        confidence=confidence,
        reason="test",
        report="test report",
        facts_digest="digest",
        model="fake",
        generated_at=pd.Timestamp(as_of).isoformat(),
    )


def test_collect_one_calls_api_twice_and_stores_only_verdict():
    client = FakeClient()
    record = sentiment_mod.collect_one(
        client,
        "600519",
        "贵州茅台",
        "2026-06-30",
        "股票：贵州茅台（600519）\n数据截至：2026-06-30",
    )
    assert len(client.calls) == 2
    assert all(call[2] == 0.0 for call in client.calls)
    assert record.verdict == "positive"
    assert record.indicator == 1
    assert record.report
    assert "score" not in record.as_dict()


def test_fact_pack_drops_news_after_snapshot_date():
    facts = sentiment_mod.build_facts(
        "600519",
        "贵州茅台",
        intelligence={
            "news": [
                {"title": "可见新闻", "published_at": "2026-11-09 10:00:00"},
                {"title": "未来新闻", "published_at": "2026-12-04 10:00:00"},
            ],
            "announcements": [
                {"title": "可见公告", "published_at": "2026-11-10"},
                {"title": "未来公告", "published_at": "2026-11-11"},
            ],
        },
        as_of="2026-11-10",
    )
    assert "可见新闻" in facts
    assert "可见公告" in facts
    assert "未来新闻" not in facts
    assert "未来公告" not in facts


def test_indicator_matrix_is_strictly_asof(tmp_path):
    symbol_a = "000001"
    symbol_b = "000002"
    sentiment_mod.save(
        [
            _record("2026-01-02", symbol_a, "positive"),
            _record("2026-01-04", symbol_a, "negative"),
            _record("2026-01-03", symbol_b, "positive"),
        ],
        "TEST",
        derived_dir=tmp_path,
    )
    dates = pd.date_range("2026-01-01", "2026-01-06", freq="D")
    matrices = sentiment_mod.indicator_matrices(
        "TEST", dates, pd.Index([symbol_a, symbol_b]), derived_dir=tmp_path
    )
    positive = matrices[sentiment_mod.POSITIVE_FEATURE]
    negative = matrices[sentiment_mod.NEGATIVE_FEATURE]
    assert positive.loc[pd.Timestamp("2026-01-01"), symbol_a] == 0.0
    assert positive.loc[pd.Timestamp("2026-01-02"), symbol_a] == 1.0
    assert positive.loc[pd.Timestamp("2026-01-03"), symbol_a] == 1.0
    assert positive.loc[pd.Timestamp("2026-01-04"), symbol_a] == 0.0
    assert negative.loc[pd.Timestamp("2026-01-03"), symbol_a] == 0.0
    assert negative.loc[pd.Timestamp("2026-01-04"), symbol_a] == 1.0
    assert positive.loc[pd.Timestamp("2026-01-02"), symbol_b] == 0.0
    assert positive.loc[pd.Timestamp("2026-01-03"), symbol_b] == 1.0
    assert negative.loc[pd.Timestamp("2026-01-03"), symbol_b] == 0.0


def test_coverage_stats_counts_material_insufficient_reports(tmp_path):
    records = [
        _record("2026-01-02", "000001", "neutral"),
        _record("2026-01-05", "000001", "neutral"),
    ]
    records[0].report = "材料不足：未取得可追溯公告与新闻。"
    records[1].report = "材料不足：历史截面缺少经营数据。"
    records.append(_record("2026-01-05", "000002", "negative"))
    sentiment_mod.save(records, "TEST", derived_dir=tmp_path)
    stats = sentiment_mod.coverage_stats(
        "TEST",
        pd.DatetimeIndex([pd.Timestamp("2026-01-02"), pd.Timestamp("2026-01-05")]),
        pd.Index(["000001", "000002"]),
        derived_dir=tmp_path,
    )
    assert stats["records"] == 3
    assert stats["material_insufficient_records"] == 2


def test_bias_uses_three_classes_not_binary_negative_for_neutral():
    latest = pd.DataFrame(
        {
            "verdict": ["positive", "negative", "neutral"],
            "confidence": [0.9, 0.8, 0.9],
            "indicator": [1, 0, 0],
        },
        index=["a", "b", "c"],
    )
    adjustment, covered = sentiment_mod.bias_series(
        latest, pd.Index(["a", "b", "c", "d"]), 0.02
    )
    assert adjustment["a"] == 0.02
    assert adjustment["b"] == -0.02
    assert adjustment["c"] == 0.0
    assert adjustment["d"] == 0.0
    assert covered.tolist() == [True, True, True, False]


def test_lot_plan_respects_cash_minimum_fee_and_weight_cap():
    from research import preferences as preferences_mod

    assert preferences_mod.capital_position_limit(50_000) == 8
    assert preferences_mod.capital_position_limit(30_000) == 5
    assert preferences_mod.capital_position_limit(1_000_000) is None


    weights = pd.Series({"a": 0.45, "b": 0.35, "c": 0.20})
    prices = pd.Series({"a": 10.0, "b": 20.0, "c": 50.0})
    costs = CostConfig()
    plan = portfolio_mod.allocate_lots(
        weights, prices, capital=50_000.0, costs=costs, max_weight=0.45
    )
    assert plan.cash >= 0.0
    assert plan.invested + plan.fees_total + plan.cash == 50_000.0
    assert (plan.weights <= 0.45 + 1e-9).all()
    assert all(int(lot) >= 1 for lot in plan.lots)
    assert all(float(fee) >= costs.min_commission for fee in plan.fees)


def test_lot_affordability_filters_expensive_stock():
    from research import preferences as preferences_mod

    symbols = [f"{index:06d}" for index in range(1, 21)]
    preference = preferences_mod.resolve(5.5, 2, positions=8)
    expected = pd.Series({symbol: 0.03 - index * 0.001 for index, symbol in enumerate(symbols)})
    prices = pd.Series(10.0, index=symbols)
    prices[symbols[0]] = 1_000.0
    scenarios = pd.DataFrame(0.01, index=range(40), columns=symbols)
    portfolio = portfolio_mod.build_portfolio(
        expected,
        scenarios,
        preference,
        mode="rank",
        prices=prices,
        capital=50_000.0,
    )
    assert symbols[0] not in portfolio.weights.index
    assert portfolio.diagnostics["lot_unaffordable"] >= 1


def test_turnover_limit_never_expands_positions():
    from research import preferences as preferences_mod

    symbols = [f"{index:06d}" for index in range(20)]
    preference = preferences_mod.resolve(5.5, 2, positions=5)
    previous = pd.Series(0.2, index=symbols[:5])
    expected = pd.Series(
        {symbols[index]: 0.01 * (20 - index) for index in range(len(symbols))}
    )
    scenarios = pd.DataFrame(
        0.0, index=range(40), columns=symbols
    )
    current = portfolio_mod.Portfolio(
        label="平衡",
        risk_level=5.5,
        weights=pd.Series(0.2, index=symbols[10:15]),
        lots=pd.Series(dtype=int),
        expected_return=0.01,
        cvar95=0.05,
        volatility=0.1,
        turnover=1.0,
        cost_estimate=0.01,
        cash_weight=0.0,
    )
    adjusted = portfolio_mod._limit_turnover(
        current, previous, scenarios, expected, preference
    )
    assert len(adjusted.weights) <= int(preference.risk["positions"])


def test_lot_target_and_trade_cost_are_execution_aware():
    from research import backtest as backtest_mod
    from research import preferences as preferences_mod

    preference = preferences_mod.resolve(5.5, 2, positions=2)
    target = pd.Series({"cheap": 0.5, "expensive": 0.5})
    prices = pd.Series({"cheap": 10.0, "expensive": 1_000.0})
    weights = backtest_mod._lot_target(
        target, prices, equity=50_000.0, preference=preference, costs=CostConfig()
    )
    assert "expensive" not in weights.index
    assert 0.0 < weights["cheap"] <= 0.5

    turnover, cost = backtest_mod._trade_cost(
        pd.Series({"a": 10_000.0}),
        pd.Series({"b": 10_000.0}),
        CostConfig(),
    )
    assert turnover == 20_000.0
    assert cost > 30.0


def test_verdict_prompt_uses_fixed_evidence_rules():
    prompt = sentiment_mod.VERDICT_SYSTEM
    assert "不做情感或措辞判断" in prompt
    assert "至少有两类独立的有利证据" in prompt
    assert "至少有两类独立的风险证据" in prompt
    assert "材料不足" in prompt
