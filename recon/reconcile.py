"""Source-to-target reconciliation driven by the mapping spec in config/.

Checks: schema, row count, missing / extra keys, duplicate keys, column-by-column values, and aggregate
tie-outs. Every check returns a CheckResult; the run is a PASS only if every check passes.

    python -m recon.reconcile --source data/source.db --target data/target.db
"""
import argparse
import sqlite3
from dataclasses import dataclass, field

import pandas as pd
import yaml


@dataclass
class CheckResult:
    category: str          # schema | completeness | uniqueness | accuracy | aggregate
    name: str
    passed: bool
    detail: str = ""
    mismatches: int = 0
    samples: list = field(default_factory=list)


def expected_value(src: pd.Series, spec: dict) -> pd.Series:
    rule = spec["rule"]
    if rule == "copy":
        return src.astype("string")
    if rule == "trim":
        return src.astype("string").str.strip()
    if rule == "round2":
        return src.astype(float).round(2)
    if rule == "lookup":
        return src.map(spec["values"]).astype("string")
    if rule == "utc_date":
        return pd.to_datetime(src).dt.strftime("%Y-%m-%d").astype("string")
    if rule == "blank_to_null":
        return src.astype("string").replace("", pd.NA)
    raise ValueError(f"unknown mapping rule {rule}")


def _read(db: str, table: str) -> pd.DataFrame:
    with sqlite3.connect(db) as con:
        return pd.read_sql(f"SELECT * FROM {table}", con, dtype={"provider_npi": str})


def _schema(db: str, table: str) -> dict[str, str]:
    with sqlite3.connect(db) as con:
        return {r[1]: r[2].upper() for r in con.execute(f"PRAGMA table_info({table})")}


def reconcile(source_db: str, target_db: str, mapping_path: str = "config/payments_mapping.yml") -> list[CheckResult]:
    with open(mapping_path) as f:
        cfg = yaml.safe_load(f)
    s_tab, t_tab = cfg["source"]["table"], cfg["target"]["table"]
    s_key, t_key = cfg["source"]["key"], cfg["target"]["key"]
    src, tgt = _read(source_db, s_tab), _read(target_db, t_tab)
    out: list[CheckResult] = []

    # schema
    actual = _schema(target_db, t_tab)
    expected = cfg["target"]["columns"]
    diff = {c: (t, actual.get(c)) for c, t in expected.items() if actual.get(c) != t}
    out.append(CheckResult("schema", "target columns and types", not diff, f"differences: {diff}" if diff else "",
                           len(diff)))

    # completeness
    out.append(CheckResult("completeness", "row count", len(src) == len(tgt),
                           f"source {len(src):,} vs target {len(tgt):,}", abs(len(src) - len(tgt))))
    missing = sorted(set(src[s_key]) - set(tgt[t_key]))
    extra = sorted(set(tgt[t_key]) - set(src[s_key]))
    out.append(CheckResult("completeness", "keys missing in target", not missing, f"{len(missing):,} missing",
                           len(missing), missing[:5]))
    out.append(CheckResult("completeness", "unexpected keys in target", not extra, f"{len(extra):,} extra",
                           len(extra), extra[:5]))

    # uniqueness
    dups = tgt[tgt[t_key].duplicated(keep=False)][t_key].unique().tolist()
    out.append(CheckResult("uniqueness", "duplicate keys in target", not dups, f"{len(dups):,} keys duplicated",
                           len(dups), dups[:5]))

    # accuracy: column by column on matching keys (first occurrence if duplicated)
    joined = src.merge(tgt.drop_duplicates(t_key), left_on=s_key, right_on=t_key, suffixes=("_src", ""))
    for col, spec in cfg["mapping"].items():
        src_col = spec["from"] if spec["from"] in src.columns and spec["from"] != col else f"{col}_src"
        exp = expected_value(joined[src_col], spec)
        act = joined[col]
        if spec["rule"] == "round2":
            bad = (act.astype(float) - exp).abs() > 0.005
        else:
            act = act.astype("string")
            bad = ~((exp == act).fillna(False) | (exp.isna() & act.isna()))
        n = int(bad.sum())
        samples = joined.loc[bad, [s_key]].assign(expected=exp[bad], actual=act[bad]).head(3).to_dict("records")
        out.append(CheckResult("accuracy", f"column {col}", n == 0, f"{n:,} rows differ", n, samples))

    # aggregates
    with sqlite3.connect(source_db) as s, sqlite3.connect(target_db) as t:
        for agg in cfg["aggregates"]:
            if "group_source" in agg:
                a = pd.read_sql(f"SELECT {agg['group_source']} AS g, {agg['source_expr']} AS v FROM {s_tab} GROUP BY 1",
                                s)
                if "group_map" in agg:
                    a["g"] = a["g"].map(agg["group_map"])
                b = pd.read_sql(f"SELECT {agg['group_target']} AS g, {agg['target_expr']} AS v FROM {t_tab} GROUP BY 1",
                                t)
                m = a.merge(b, on="g", how="outer", suffixes=("_s", "_t")).fillna(0)
                bad = m[(m["v_s"] - m["v_t"]).abs() > 0.005]
                out.append(CheckResult("aggregate", agg["name"], bad.empty, f"{len(bad)} groups differ", len(bad),
                                       bad.head(3).to_dict("records")))
            else:
                a = s.execute(f"SELECT {agg['source_expr']} FROM {s_tab}").fetchone()[0]
                b = t.execute(f"SELECT {agg['target_expr']} FROM {t_tab}").fetchone()[0]
                ok = abs(a - b) < 0.005
                detail = f"source {a:,.2f} vs target {b:,.2f}"
                out.append(CheckResult("aggregate", agg["name"], ok, detail, int(not ok)))
    return out


def summary(results: list[CheckResult]) -> pd.DataFrame:
    return pd.DataFrame([{"category": r.category, "check": r.name, "status": "PASS" if r.passed else "FAIL",
                          "mismatches": r.mismatches, "detail": r.detail} for r in results])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", default="data/source.db")
    ap.add_argument("--target", default="data/target.db")
    a = ap.parse_args()
    res = reconcile(a.source, a.target)
    print(summary(res).to_string(index=False))
    raise SystemExit(0 if all(r.passed for r in res) else 1)
