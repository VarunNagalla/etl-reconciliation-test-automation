"""Data tests on the loaded warehouse table itself (no source needed)."""
import sqlite3

import pandas as pd
import pytest


@pytest.fixture(scope="module")
def fact(clean_target):
    with sqlite3.connect(clean_target) as con:
        return pd.read_sql("SELECT * FROM fact_payment", con, dtype={"provider_npi": str})


def test_status_domain(fact):
    assert set(fact["payment_status"]) <= {"Paid", "Reversed", "Voided"}


def test_npi_is_ten_digits(fact):
    assert fact["provider_npi"].str.fullmatch(r"\d{10}").all()


def test_amounts_positive_with_two_decimals(fact):
    assert (fact["amount_usd"] > 0).all()
    assert ((fact["amount_usd"] * 100).round(6) % 1 == 0).all()


def test_paid_date_matches_timestamp(fact):
    assert (fact["paid_date"] == fact["paid_ts_utc"].str.slice(0, 10)).all()


def test_paid_dates_inside_2025(fact):
    assert fact["paid_date"].between("2025-01-01", "2025-12-31").all()


def test_no_blank_strings_in_notes(fact):
    assert not (fact["remit_note"].fillna("x").str.strip() == "").any()
