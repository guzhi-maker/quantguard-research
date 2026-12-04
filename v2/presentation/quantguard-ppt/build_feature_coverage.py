"""Build presentation-ready factor coverage data from the formal snapshot."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SNAPSHOT = "RAW-20261110-225213-E359DC"
DERIVED = ROOT / "data" / "derived" / SNAPSHOT
RAW_FILES = sorted((DERIVED / "parquet" / "market_daily").glob("year=*/*.parquet"))
FACTOR_FILES = sorted((DERIVED / "factors" / "factor_panel").glob("year=*/*.parquet"))
OUT = ROOT / "v2" / "docs" / "reports" / "ppt-data"
OUT.mkdir(parents=True, exist_ok=True)

PRICE_FEATURES = [
    "momentum_20",
    "momentum_60",
    "volatility_20",
    "volatility_60",
    "max_drawdown_60",
    "amount_ratio_5_20",
    "amihud_20",
    "gap_open_5",
    "industry_relative_momentum_20",
    "residual_vol_20",
]
FACTOR_FEATURES = [
    "ep_ttm",
    "bp_ttm",
    "sp_ttm",
    "cfp_ttm",
    "div_yield",
    "roe_ttm",
    "roa_ttm",
    "gross_margin",
    "net_margin",
    "ocf_ni_ratio",
    "ni_growth_q",
    "rev_growth_q",
    "leverage",
    "residual_vol",
]
GROUPS = {
    **{name: "量价与流动性" for name in PRICE_FEATURES},
    **{
        name: "价值"
        for name in ["ep_ttm", "bp_ttm", "sp_ttm", "cfp_ttm", "div_yield"]
    },
    **{
        name: "质量"
        for name in ["roe_ttm", "roa_ttm", "gross_margin", "net_margin", "ocf_ni_ratio"]
    },
    **{name: "成长" for name in ["ni_growth_q", "rev_growth_q"]},
    **{name: "风险中性" for name in ["leverage", "residual_vol"]},
}
LABELS = {
    "momentum_20": "20日动量",
    "momentum_60": "60日动量",
    "volatility_20": "20日波动",
    "volatility_60": "60日波动",
    "max_drawdown_60": "60日最大回撤",
    "amount_ratio_5_20": "成交额短长比",
    "amihud_20": "Amihud非流动性",
    "gap_open_5": "5日平均跳空",
    "industry_relative_momentum_20": "行业相对动量",
    "residual_vol_20": "20日残差波动",
    "ep_ttm": "盈利收益率",
    "bp_ttm": "账面市值比",
    "sp_ttm": "营收市值比",
    "cfp_ttm": "现金流市值比",
    "div_yield": "股息率",
    "roe_ttm": "净资产收益率",
    "roa_ttm": "总资产收益率",
    "gross_margin": "毛利率",
    "net_margin": "净利率",
    "ocf_ni_ratio": "现金流利润比",
    "ni_growth_q": "单季净利润同比",
    "rev_growth_q": "单季营收同比",
    "leverage": "杠杆率",
    "residual_vol": "原残差波动率",
    "llm_positive": "文本有利证据",
    "llm_negative": "文本风险证据",
}


def pivoted(columns: list[str]) -> dict[str, pd.DataFrame]:
    frame = pd.read_parquet(RAW_FILES, columns=["date", "symbol", *columns])
    frame["date"] = pd.to_datetime(frame["date"])
    frame["symbol"] = frame["symbol"].astype(str).str.zfill(6)
    return {
        column: frame.pivot(index="date", columns="symbol", values=column).sort_index()
        for column in columns
    }


def coverage_rows() -> list[dict]:
    raw = pivoted(["close", "open", "volume", "amount", "turnover"])
    close = raw["close"].astype(float)
    open_price = raw["open"].astype(float)
    volume = raw["volume"].astype(float)
    amount = raw["amount"].astype(float).clip(lower=1.0)
    returns = close.pct_change(fill_method=None)

    profiles = pd.read_parquet(DERIVED / "factors" / "profiles.parquet", columns=["symbol", "industry"])
    profiles["symbol"] = profiles["symbol"].astype(str).str.zfill(6)
    industry = profiles.drop_duplicates("symbol", keep="last").set_index("symbol")["industry"].astype(str)
    industry = industry.reindex(close.columns).fillna("未分类")

    features: dict[str, pd.DataFrame] = {
        "momentum_20": close / close.shift(20) - 1.0,
        "momentum_60": close / close.shift(60) - 1.0,
        "volatility_20": returns.rolling(20, min_periods=10).std(ddof=1) * np.sqrt(252),
        "volatility_60": returns.rolling(60, min_periods=30).std(ddof=1) * np.sqrt(252),
        "max_drawdown_60": close / close.rolling(60, min_periods=30).max() - 1.0,
        "amount_ratio_5_20": amount.rolling(5, min_periods=3).mean()
        / amount.rolling(20, min_periods=10).mean(),
        "amihud_20": (returns.abs() / amount).rolling(20, min_periods=10).mean(),
        "gap_open_5": (open_price / close.shift(1) - 1.0).rolling(5, min_periods=3).mean(),
    }
    momentum_20 = close / close.shift(20) - 1.0
    industry_mean = momentum_20.T.groupby(industry).transform("mean").T
    features["industry_relative_momentum_20"] = momentum_20 - industry_mean

    market = returns.mean(axis=1)
    mean_y = returns.rolling(20, min_periods=10).mean()
    mean_x = market.rolling(20, min_periods=10).mean()
    cov = (returns.mul(market, axis=0)).rolling(20, min_periods=10).mean() - mean_y.mul(mean_x, axis=0)
    var_y = returns.pow(2).rolling(20, min_periods=10).mean() - mean_y.pow(2)
    var_x = market.pow(2).rolling(20, min_periods=10).mean() - mean_x.pow(2)
    beta = cov.div(var_x.replace(0.0, np.nan), axis=0)
    residual_var = var_y - beta * cov
    features["residual_vol_20"] = np.sqrt(residual_var.clip(lower=0.0))

    factor_frame = pd.read_parquet(
        FACTOR_FILES,
        columns=["date", "symbol", *FACTOR_FEATURES],
    )
    total_rows = int(len(factor_frame))
    rows: list[dict] = []
    for name in PRICE_FEATURES:
        non_null = int(features[name].notna().to_numpy().sum())
        rows.append(
            {
                "group": GROUPS[name],
                "feature": name,
                "label_cn": LABELS[name],
                "coverage": non_null / max(1, total_rows),
                "non_null_rows": non_null,
                "denominator_rows": total_rows,
                "source": "price panel",
            }
        )
    for name in FACTOR_FEATURES:
        non_null = int(factor_frame[name].notna().sum())
        rows.append(
            {
                "group": GROUPS[name],
                "feature": name,
                "label_cn": LABELS[name],
                "coverage": non_null / max(1, total_rows),
                "non_null_rows": non_null,
                "denominator_rows": total_rows,
                "source": "factor panel",
            }
        )
    # Semantic coverage, not non-null fill rate: missing reports are encoded as 0/0.
    rows.append(
        {
            "group": "文本研判",
            "feature": "llm_positive",
            "label_cn": LABELS["llm_positive"],
            "coverage": 0.0,
            "non_null_rows": 0,
            "denominator_rows": total_rows,
            "source": "text evidence records",
        }
    )
    rows.append(
        {
            "group": "文本研判",
            "feature": "llm_negative",
            "label_cn": LABELS["llm_negative"],
            "coverage": 1540 / total_rows,
            "non_null_rows": 1540,
            "denominator_rows": total_rows,
            "source": "text evidence records",
        }
    )
    return rows


def main() -> None:
    rows = coverage_rows()
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "selected_factor_coverage.csv", index=False, encoding="utf-8-sig")

    group_rows = []
    for group, frame in table.groupby("group", sort=False):
        group_rows.append(
            {
                "group": group,
                "feature_count": int(len(frame)),
                "median_coverage": float(frame["coverage"].median()),
                "min_coverage": float(frame["coverage"].min()),
                "max_coverage": float(frame["coverage"].max()),
            }
        )
    pd.DataFrame(group_rows).to_csv(
        OUT / "factor_group_coverage.csv", index=False, encoding="utf-8-sig"
    )
    print(table.to_string(index=False))
    print(f"wrote {OUT / 'selected_factor_coverage.csv'}")


if __name__ == "__main__":
    main()
