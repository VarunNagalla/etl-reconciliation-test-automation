"""Reconciliation report: Excel workbook + markdown summary + chart images."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from recon.reconcile import CheckResult, summary  # noqa: E402

INK, INK2, GRID, PASS_C, FAIL_C = "#191919", "#666666", "#e6e6e6", "#1f8a4c", "#d03b3b"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.edgecolor": GRID,
    "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "axes.axisbelow": True,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
})
FOOT = "Synthetic payment data. Release v1.1 has known regressions switched on to show what the checks catch."
CATS = ["schema", "completeness", "uniqueness", "accuracy", "aggregate"]


def write_reports(runs: dict[str, list[CheckResult]], out_dir: str = "reports") -> None:
    o = Path(out_dir)
    o.mkdir(exist_ok=True)
    with pd.ExcelWriter(o / "reconciliation_report.xlsx") as xw:
        for release, res in runs.items():
            summary(res).to_excel(xw, sheet_name=release, index=False)
            rows = [dict(check=r.name, **s) for r in res for s in r.samples if isinstance(s, dict)]
            if rows:
                pd.DataFrame(rows).to_excel(xw, sheet_name=f"{release} samples", index=False)
    lines = ["# Reconciliation report", ""]
    for release, res in runs.items():
        n_fail = sum(not r.passed for r in res)
        lines += [f"## {release}: {'PASS' if n_fail == 0 else f'FAIL ({n_fail} checks)'}", "",
                  "| Category | Check | Status | Mismatches | Detail |", "|---|---|---|---:|---|"]
        lines += [f"| {r.category} | {r.name} | {'PASS' if r.passed else 'FAIL'} | {r.mismatches:,} | {r.detail} |"
                  for r in res]
        lines.append("")
    (o / "reconciliation_report.md").write_text("\n".join(lines))


def chart_release_comparison(runs: dict[str, list[CheckResult]], out: Path) -> None:
    fig, axes = plt.subplots(1, len(runs), figsize=(13, 4.6), dpi=150, sharey=True)
    for ax, (release, res) in zip(axes, runs.items(), strict=True):
        df = summary(res)
        p = df.groupby("category")["status"].value_counts().unstack(fill_value=0).reindex(CATS, fill_value=0)
        for col in ("PASS", "FAIL"):
            if col not in p:
                p[col] = 0
        passed, failed = p["PASS"], p["FAIL"]
        ax.barh(CATS, passed, color=PASS_C, height=0.6, label="Pass")
        ax.barh(CATS, failed, left=passed, color=FAIL_C, height=0.6, label="Fail")
        for i, (a, b) in enumerate(zip(passed, failed, strict=True)):
            ax.text(a + b + 0.15, i, f"{a} pass" + (f" · {b} fail" if b else ""), va="center", fontsize=9,
                    color=INK2)
        verdict = "all checks pass" if failed.sum() == 0 else f"{failed.sum()} of {len(df)} checks fail"
        ax.set_title(f"Release {release}: {verdict}")
        ax.set_xlim(0, 13)
        ax.set_xlabel("Checks")
        ax.invert_yaxis()
    axes[0].legend(frameon=False, loc="lower right")
    fig.text(0.01, 0.01, FOOT, fontsize=8, color=INK2)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(out / "recon_release_comparison.png", facecolor="white")
    plt.close(fig)


def chart_mismatches(res: list[CheckResult], release: str, out: Path) -> None:
    df = summary(res)
    df = df[df["status"] == "FAIL"].sort_values("mismatches")
    fig, ax = plt.subplots(figsize=(13, 4.8), dpi=150)
    ax.barh(df["category"] + " · " + df["check"], df["mismatches"], color=FAIL_C, height=0.6)
    ax.set_xscale("log")
    for i, (m, d) in enumerate(zip(df["mismatches"], df["detail"], strict=True)):
        ax.text(m * 1.15, i, d, va="center", fontsize=8.5, color=INK2)
    ax.set_xlim(0.8, df["mismatches"].max() * 12)
    ax.set_xlabel("Mismatching rows / keys / groups (log scale)")
    ax.set_title(f"What the checks caught in release {release}")
    fig.text(0.01, 0.01, FOOT, fontsize=8, color=INK2)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(out / "recon_mismatches.png", facecolor="white")
    plt.close(fig)
