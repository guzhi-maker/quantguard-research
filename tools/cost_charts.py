"""Compatibility entry point for the cost-economics charts.

The authoritative renderer lives in ``build_native_figures.py`` so there is one
product-economics layout and no stale two-panel chart can be regenerated here.
"""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"


def load(name: str) -> dict:
    text = (REPORTS / name).read_text(encoding="utf-8")
    import re

    text = re.sub(r"([:\[,]\s*)(-?Infinity|NaN)(?=\s*[,}\]])", r"\1null", text)
    return json.loads(text)


def main() -> int:
    import build_native_figures as native

    native.cost_figures()
    total = sum(len(problems) for problems in native.ISSUES.values())
    print("\nlayout check")
    for stem in sorted(native.ISSUES):
        problems = native.ISSUES[stem]
        print(f"  {stem:26s} {'OK' if not problems else f'{len(problems)} issue(s)'}")
    print(f"\n{len(native.ISSUES)} figures, {total} layout issue(s)")
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())
