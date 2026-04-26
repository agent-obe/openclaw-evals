from __future__ import annotations

import argparse
from pathlib import Path

from openclaw_eval.paths import repo_root
from openclaw_eval.runner import _run_id_prefix, run


def main() -> None:
    p = argparse.ArgumentParser(
        prog="openclaw-eval", description="Run OpenClaw eval harness"
    )
    sub = p.add_subparsers(dest="cmd", required=True, metavar="CMD")
    r = sub.add_parser("run", help="Run full suite")
    r.add_argument("--profile", default="baseline", help="Profile name (profiles/<name>.json)")
    r.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output directory (default: runs/<auto-id>)",
    )
    r.add_argument("--seed", type=int, default=None, help="RNG seed (default: EVAL_SEED or 42)")
    r.add_argument(
        "--fixtures",
        type=Path,
        default=None,
        help="Fixture root (default: ./fixtures)",
    )
    args = p.parse_args()
    if args.cmd == "run":
        root = repo_root()
        out = args.out
        if out is None:
            out = root / "runs" / _run_id_prefix()
        fr = args.fixtures or (root / "fixtures")
        m = run(out, args.profile, seed=args.seed, fixture_root=fr)
        print(m.get("run_id", out.name), "suite_pass=", m.get("suite_pass"))


if __name__ == "__main__":
    main()
