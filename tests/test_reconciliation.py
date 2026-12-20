"""The regression suite a QA engineer runs before an ETL release is promoted."""
import pytest

from recon.etl import KNOWN_BUGS, run
from recon.reconcile import reconcile

# which checks must fail when each regression is present
EXPECTED_FAILURES = {
    "drop_reversed": {"row count", "keys missing in target", "count by status", "total amount"},
    "round_amounts": {"column amount_usd", "total amount", "amount by payer"},
    "local_time": {"column paid_date"},
    "truncate_note": {"column remit_note"},
    "duplicate_load": {"row count", "duplicate keys in target", "total amount", "amount by payer"},
    "status_map": {"column payment_status", "count by status"},
}


def failed(results):
    return {r.name for r in results if not r.passed}


def test_clean_release_passes_every_check(source_db, clean_target):
    results = reconcile(source_db, clean_target)
    assert failed(results) == set()
    assert len(results) == 17


def test_every_known_bug_has_an_expectation():
    assert set(EXPECTED_FAILURES) == KNOWN_BUGS


@pytest.mark.parametrize("bug", sorted(KNOWN_BUGS))
def test_each_regression_is_caught(bug, source_db, tmp_path):
    target = str(tmp_path / "t.db")
    run(source_db, target, "v-test", {bug})
    caught = failed(reconcile(source_db, target))
    assert EXPECTED_FAILURES[bug] <= caught, f"{bug}: expected {EXPECTED_FAILURES[bug]}, got {caught}"


def test_unknown_bug_name_is_rejected(source_db, tmp_path):
    with pytest.raises(ValueError):
        run(source_db, str(tmp_path / "t.db"), "v-test", {"typo_bug"})
