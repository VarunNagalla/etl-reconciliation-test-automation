"""Synthetic source system: a claims-payment ledger (the system of record the ETL reads from).

    python -m recon.source --out data/source.db
"""
import argparse
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

PAYERS = ["Commercial", "Medicare Advantage", "Medicaid", "Exchange"]
METHODS = ["EFT", "Check", "Virtual card"]


def build_source(path: str = "data/source.db", seed: int = 5, n: int = 20000) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    start = datetime(2025, 1, 1)
    paid_at = [start + timedelta(minutes=int(m)) for m in rng.integers(0, 365 * 24 * 60, n)]
    df = pd.DataFrame({
        "payment_id": np.arange(1, n + 1),
        "claim_ref": [f"CLM-{2025}{i:07d}" for i in rng.choice(10_000_000, n, replace=False)],
        "provider_npi": rng.integers(1_000_000_000, 1_999_999_999, n).astype(str),
        "payer_segment": rng.choice(PAYERS, n, p=[0.45, 0.25, 0.2, 0.1]),
        "payment_method": rng.choice(METHODS, n, p=[0.7, 0.2, 0.1]),
        "amount": rng.gamma(1.8, 210.0, n).round(2),
        "status_code": rng.choice(["P", "R", "V"], n, p=[0.93, 0.05, 0.02]),  # paid, reversed, voided
        "paid_at_utc": [t.strftime("%Y-%m-%d %H:%M:%S") for t in paid_at],
        "remit_note": rng.choice(["", "Adjusted per contract", "Interest included", "Partial payment"], n,
                                 p=[0.7, 0.15, 0.05, 0.1]),
    })
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as con:
        df.to_sql("payments", con, if_exists="replace", index=False)
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="data/source.db")
    a = ap.parse_args()
    print(f"payments: {len(build_source(a.out)):,} rows -> {a.out}")
