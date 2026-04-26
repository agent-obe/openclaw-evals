from __future__ import annotations

import argparse
from pathlib import Path

from openclaw_eval.compare_runs import compare


def main() -> None:
    p = argparse.ArgumentParser(prog="openclaw-eval-compare", description="Compare two runs")
    p.add_argument("--baseline", type=Path, required=True)
    p.add_argument("--custom", type=Path, required=True)
    p.add_argument(
        "--out", type=Path, required=True, help="Output dir for compare.json and COMPARE.md"
    )
    a = p.parse_args()
    rep = compare(a.baseline, a.custom, a.out)
    print("compare pass=", rep.get("pass"))


if __name__ == "__main__":
    main()
