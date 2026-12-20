# ETL Reconciliation & Data Test Automation

**Author:** Varun Nagalla · Data Analyst | Data Engineer · Greater Chicago Area · [LinkedIn](https://www.linkedin.com/in/varunnagalla007)

[![CI](https://github.com/VarunNagalla/etl-reconciliation-test-automation/actions/workflows/ci.yml/badge.svg)](https://github.com/VarunNagalla/etl-reconciliation-test-automation/actions/workflows/ci.yml)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-15%20tests-0A9EDC?logo=pytest&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-SQLite-003B57?logo=sqlite&logoColor=white)
![Data](https://img.shields.io/badge/data-100%25%20synthetic-blueviolet)

A **data quality engineering / ETL testing** project. A claims-payment ETL loads a warehouse table; a
**spec-driven reconciliation engine** compares source and target (schema, row counts, missing and extra keys,
duplicates, every mapped column, and financial tie-outs), and a **pytest regression suite** proves that each
known kind of ETL bug is caught before a release is promoted. CI blocks the merge if the correct release does
not reconcile cleanly.

> **New here?** Follow [GETTING_STARTED.md](GETTING_STARTED.md): install, clone, create the data, run the checks.

> **All data is synthetic** — 20,000 fictional payments. No real PHI, employer or client data. Release v1.1
> deliberately contains six regressions so the checks have something to catch.

## Release check results

![Checks by category for each release](assets/recon_release_comparison.png)

![What the checks caught in release v1.1](assets/recon_mismatches.png)

<sub>Produced by `python scripts/run_release_check.py` and refreshed by the [Chart images](.github/workflows/charts.yml) workflow.</sub>

## How it works

```mermaid
flowchart LR
    S[(source.db<br/>payments ledger)] --> E[ETL release<br/>v1.0 or v1.1]
    E --> T[(target.db<br/>fact_payment)]
    M[config/payments_mapping.yml<br/>source-to-target spec] --> R
    S --> R[reconcile.py<br/>17 checks]
    T --> R
    R --> X[reconciliation_report.xlsx<br/>+ .md + charts]
    R --> G{all pass?}
    G -- yes --> P[promote release]
    G -- no --> B[block: show failing checks<br/>and sample rows]
```

The checks are written from the **mapping spec**, not from the ETL code, so a bug in the ETL cannot hide
itself by also changing the test.

## The 17 checks

| Category | Checks |
|---|---|
| Schema | target columns and data types match the spec |
| Completeness | row count; keys missing in target; unexpected keys in target |
| Uniqueness | duplicate keys in target |
| Accuracy | each of 9 mapped columns, row by row: copy, trim, round to cents, status code lookup, UTC date, blank → null |
| Aggregate | total amount; amount by payer segment; count by status |

Every failure records how many rows differ and a few **sample rows with expected vs actual values**.

## Regressions the suite is proven to catch

| Bug switched on in the ETL | Checks that fail |
|---|---|
| `drop_reversed` — reversed payments filtered out | row count, keys missing, count by status, total amount |
| `round_amounts` — amounts rounded to whole dollars | column amount_usd, total amount, amount by payer |
| `local_time` — dates taken after converting to US Central | column paid_date |
| `truncate_note` — remit note cut to 10 characters | column remit_note |
| `duplicate_load` — part of the batch loaded twice | row count, duplicate keys, total amount, amount by payer |
| `status_map` — voided payments mapped to "Paid" | column payment_status, count by status |

`tests/test_reconciliation.py` runs the ETL once per bug and asserts these checks fail; a clean release
must pass all 17. `tests/test_target_data.py` adds data tests on the warehouse table itself (status domain,
10-digit NPI, positive two-decimal amounts, date consistency, no blank strings).

## How to run

```bash
git clone https://github.com/VarunNagalla/etl-reconciliation-test-automation.git
cd etl-reconciliation-test-automation
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/run_release_check.py     # both releases, reports/ and assets/
pytest -q                               # 15 tests
```

Check one release by hand:

```bash
python -m recon.source
python -m recon.etl --release v1.2 --bugs local_time
python -m recon.reconcile        # prints the 17 checks; exit code 1 if any fail
```

## Repository layout

```
recon/source.py              synthetic payments ledger (source system)
recon/etl.py                 the ETL under test, with switchable known regressions
recon/reconcile.py           spec-driven source-to-target checks
recon/report.py              Excel + markdown report, charts
config/payments_mapping.yml  source-to-target mapping and tie-outs
scripts/run_release_check.py v1.0 vs v1.1
tests/                       pytest regression suite and target data tests
```

## Skills demonstrated

**Data quality / ETL testing** (source-to-target mapping, reconciliation, regression testing, release gates) ·
**Python** (pandas, dataclasses) · **SQL** · **pytest** (fixtures, parametrization) · **YAML specs** ·
**Excel reporting** · **GitHub Actions CI**

## Author

**Varun Nagalla** — Data Analyst | Data Engineer, Greater Chicago Area ·
[LinkedIn](https://www.linkedin.com/in/varunnagalla007) · [GitHub](https://github.com/VarunNagalla)

## License

[MIT](LICENSE)
