import tempfile
from pathlib import Path

from openclaw_eval.compare_runs import compare
from openclaw_eval.paths import repo_root
from openclaw_eval.runner import run


def test_run_baseline_smoke():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "r"
        m = run(out, "baseline", seed=42, fixture_root=repo_root() / "fixtures")
        assert "suites" in m
        assert (out / "metrics.json").is_file()
        assert (out / "manifest.json").is_file()
        assert (out / "SUMMARY.md").is_file()


def test_compare():
    with tempfile.TemporaryDirectory() as tmp:
        b = Path(tmp) / "b"
        c = Path(tmp) / "c"
        o = Path(tmp) / "o"
        run(b, "baseline", seed=1, fixture_root=repo_root() / "fixtures")
        run(c, "custom", seed=1, fixture_root=repo_root() / "fixtures")
        rep = compare(b, c, o)
        assert "rows" in rep
        assert (o / "compare.json").is_file()
