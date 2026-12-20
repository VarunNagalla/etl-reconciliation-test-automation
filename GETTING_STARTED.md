# Getting started — a beginner's step-by-step guide

**Project:** ETL Reconciliation & Data Test Automation · **Author:** Varun Nagalla

This guide assumes you have never run this project before. Everything uses **synthetic (fake) data**.

---

## 1. What does this project do?

An **ETL** job copies payment records from a source system into a data warehouse, changing them a little on
the way (renaming columns, converting codes, rounding money). When someone changes that ETL, how do you know
they did not break something? You **reconcile**: compare what went in with what came out.

```
Step 1  source.py      creates a fake "source system" with 20,000 payments (SQLite file)
Step 2  etl.py         copies them into the warehouse table fact_payment
Step 3  reconcile.py   compares source and warehouse with 17 checks, using the mapping spec in config/
Step 4  report.py      writes an Excel + markdown report and two charts
```

The demo runs two versions ("releases") of the ETL: **v1.0** is correct; **v1.1** has six bugs switched on on
purpose. The checks should pass for v1.0 and catch every bug in v1.1.

| Word | Plain meaning |
|---|---|
| **Source / target** | Where data comes from / where it is loaded to |
| **Mapping spec** | A document saying how each target column is made from the source |
| **Reconciliation** | Proving the target matches the source: counts, keys, values, totals |
| **Regression** | Something that used to work and is now broken |
| **Tie-out** | Totals that must be equal in both places, like total dollars paid |

## 2. Install the tools (one time)

1. **Python 3.10+** — https://www.python.org/downloads/ (Windows: tick "Add Python to PATH").
2. **Git** — https://git-scm.com/downloads

## 3. Clone the project

```bash
git clone https://github.com/VarunNagalla/etl-reconciliation-test-automation.git
cd etl-reconciliation-test-automation
```

## 4. Install the packages

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 5. Run the release check (creates all the data)

```bash
python scripts/run_release_check.py
```

Expected output:

```
v1.0: loaded 20,000 rows, 0 failed checks
v1.1: loaded 19,093 rows, 10 failed checks
```

Open `reports/reconciliation_report.xlsx`: one sheet per release, plus sample rows showing **expected vs
actual** values for each failure. `reports/reconciliation_report.md` has the same in text.

## 6. Try it by hand

```bash
python -m recon.source                                  # build the source
python -m recon.etl --release v2.0 --bugs round_amounts # load with one bug
python -m recon.reconcile                               # see which checks fail
python -m recon.etl --release v2.0                      # load correctly
python -m recon.reconcile                               # all PASS, exit code 0
```

Bugs you can switch on (comma-separated): `drop_reversed`, `round_amounts`, `local_time`, `truncate_note`,
`duplicate_load`, `status_map`.

## 7. Run the automated test suite

```bash
pytest -q
```

15 tests: the clean release passes all 17 checks, each bug is caught by the right checks, and the warehouse
table passes its own data tests. GitHub Actions runs the same suite on every push.

## 8. Read the spec

Open `config/payments_mapping.yml`. Each target column says where it comes from and the rule
(`copy`, `trim`, `round2`, `lookup`, `utc_date`, `blank_to_null`). To test a new column, add a line there —
no Python change needed.

## 9. Common problems

| Problem | Fix |
|---|---|
| `No module named recon` | Run commands from the project's top folder |
| `no such table: payments` | Run `python -m recon.source` first |
| `No module named yaml` | Activate the virtual environment and `pip install -r requirements.txt` |
| Excel file is locked | Close it in Excel and run again |
