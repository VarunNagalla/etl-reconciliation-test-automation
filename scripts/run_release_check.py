"""Release check: load the same source with two ETL releases and reconcile each against the source.

v1.0 is the correct ETL. v1.1 switches on six known regressions, to show what the checks catch.

    python scripts/run_release_check.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from recon.etl import KNOWN_BUGS, run  # noqa: E402
from recon.reconcile import reconcile, summary  # noqa: E402
from recon.report import chart_mismatches, chart_release_comparison, write_reports  # noqa: E402
from recon.source import build_source  # noqa: E402

RELEASES = {"v1.0": set(), "v1.1": set(KNOWN_BUGS)}

if __name__ == "__main__":
    build_source("data/source.db")
    runs = {}
    for release, bugs in RELEASES.items():
        target = f"data/target_{release}.db"
        n = run("data/source.db", target, release, bugs)
        runs[release] = reconcile("data/source.db", target)
        fails = summary(runs[release]).query("status == 'FAIL'")
        print(f"{release}: loaded {n:,} rows, {len(fails)} failed checks")
    write_reports(runs)
    Path("assets").mkdir(exist_ok=True)
    chart_release_comparison(runs, Path("assets"))
    chart_mismatches(runs["v1.1"], "v1.1", Path("assets"))
    print("wrote reports/reconciliation_report.xlsx, reports/reconciliation_report.md, assets/recon_*.png")
