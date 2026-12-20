"""The ETL under test: source.payments -> warehouse fact_payment.

`bugs` switches on known regressions so the test suite can prove it catches each one:
    drop_reversed   reversed payments filtered out by mistake
    round_amounts   amounts rounded to whole dollars
    local_time      timestamps converted to US Central before taking the date
    truncate_note   remit note cut to 10 characters
    duplicate_load  part of the batch loaded twice
    status_map      voided payments mapped to "Paid"

    python -m recon.etl --source data/source.db --target data/target.db --bugs round_amounts,local_time
"""
import argparse
import sqlite3
from pathlib import Path

import pandas as pd

KNOWN_BUGS = {"drop_reversed", "round_amounts", "local_time", "truncate_note", "duplicate_load", "status_map"}
STATUS = {"P": "Paid", "R": "Reversed", "V": "Voided"}

TARGET_DDL = """
DROP TABLE IF EXISTS fact_payment;
CREATE TABLE fact_payment (
    payment_id     INTEGER NOT NULL,
    claim_ref      TEXT    NOT NULL,
    provider_npi   TEXT    NOT NULL,
    payer_segment  TEXT    NOT NULL,
    payment_method TEXT    NOT NULL,
    amount_usd     NUMERIC NOT NULL,
    payment_status TEXT    NOT NULL,
    paid_ts_utc    TEXT    NOT NULL,
    paid_date      TEXT    NOT NULL,
    remit_note     TEXT,
    load_release   TEXT    NOT NULL
);
"""


def transform(src: pd.DataFrame, release: str, bugs: set[str] = frozenset()) -> pd.DataFrame:
    unknown = set(bugs) - KNOWN_BUGS
    if unknown:
        raise ValueError(f"unknown bugs: {sorted(unknown)}")
    df = src.copy()
    if "drop_reversed" in bugs:
        df = df[df["status_code"] != "R"]
    ts = pd.to_datetime(df["paid_at_utc"])
    if "local_time" in bugs:
        ts = ts - pd.Timedelta(hours=6)
    status = df["status_code"].map(STATUS)
    if "status_map" in bugs:
        status = status.replace({"Voided": "Paid"})
    out = pd.DataFrame({
        "payment_id": df["payment_id"],
        "claim_ref": df["claim_ref"].str.strip(),
        "provider_npi": df["provider_npi"],
        "payer_segment": df["payer_segment"],
        "payment_method": df["payment_method"],
        "amount_usd": df["amount"].round(0) if "round_amounts" in bugs else df["amount"].round(2),
        "payment_status": status,
        "paid_ts_utc": df["paid_at_utc"],
        "paid_date": ts.dt.strftime("%Y-%m-%d"),
        "remit_note": df["remit_note"].fillna("").str.slice(0, 10 if "truncate_note" in bugs else None)
        .replace("", None),
        "load_release": release,
    })
    if "duplicate_load" in bugs:
        out = pd.concat([out, out.sample(frac=0.005, random_state=1)], ignore_index=True)
    return out


def run(source_db: str, target_db: str, release: str = "v1.0", bugs: set[str] = frozenset()) -> int:
    with sqlite3.connect(source_db) as s:
        src = pd.read_sql("SELECT * FROM payments", s, dtype={"provider_npi": str})
    out = transform(src, release, set(bugs))
    Path(target_db).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(target_db) as t:
        t.executescript(TARGET_DDL)
        out.to_sql("fact_payment", t, if_exists="append", index=False)
    return len(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", default="data/source.db")
    ap.add_argument("--target", default="data/target.db")
    ap.add_argument("--release", default="v1.0")
    ap.add_argument("--bugs", default="")
    a = ap.parse_args()
    n = run(a.source, a.target, a.release, {b for b in a.bugs.split(",") if b})
    print(f"loaded {n:,} rows into fact_payment ({a.release})")
