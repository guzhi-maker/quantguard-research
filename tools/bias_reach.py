"""Quantify how far sentiment-covered stocks are from the top-8 selection cut.

For each sentiment cross-section that also exists in the score cache, compute:
- the best-ranked covered symbol,
- the top-8 score cutoff,
- the bias (in percentage points) that would be required to pull it in.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for entry in (ROOT, ROOT / "v2"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from research import sentiment  # noqa: E402

RUN_ID = "RAW-20261110-225213-E359DC"
SHRINK = 0.35
CLIP = 0.20
OUT = ROOT / "v2" / "docs" / "reports" / "ppt-data" / "ai_bias_reach.csv"


def main() -> int:
    scores = pd.read_csv(ROOT / "reports" / "v2-final-scores-h2.csv", dtype={"symbol": str})
    ledger = pd.read_parquet(
        ROOT / "data" / "derived" / RUN_ID / "sentiment" / "llm_sentiment.parquet"
    )
    dates = sorted(ledger["as_of"].astype(str).unique())
    rows = []
    for date in dates:
        day = scores[scores["date"] == date]
        if day.empty:
            continue
        day = day.dropna(subset=["P50"]).set_index("symbol")
        raw = day["P50"] * 10
        expected = (raw.mean() + SHRINK * (raw - raw.mean())).clip(-CLIP, CLIP)
        ordered = expected.sort_values(ascending=False)
        cutoff = float(ordered.iloc[7])
        latest = sentiment.load_latest(RUN_ID, date)
        covered = [symbol for symbol in latest.index if symbol in expected.index]
        if not covered:
            continue
        best = max(covered, key=lambda symbol: expected[symbol])
        rank = int((expected > expected[best]).sum()) + 1
        rows.append(
            {
                "as_of": date,
                "covered_symbols": len(covered),
                "best_symbol": best,
                "best_score": round(float(expected[best]), 6),
                "best_rank": rank,
                "top8_cutoff": round(cutoff, 6),
                "required_bias_pp": round(float(cutoff - expected[best]) * 100, 2),
            }
        )
    frame = pd.DataFrame(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(frame.to_string(index=False))
    print(f"written: {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
