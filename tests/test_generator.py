import pandas as pd
import pytest

from generate_synthetic_data import generate, monthly_payment

AS_OF = pd.Timestamp("2026-12-01")


@pytest.fixture(scope="module")
def data():
    return generate(500, seed=42, as_of=AS_OF)


def test_monthly_payment_matches_known_value():
    # $12,000 at 12% over 12 months is about $1,066.18 a month
    assert monthly_payment(12000, 0.12, 12) == pytest.approx(1066.18, abs=0.05)


def test_same_seed_produces_identical_loans():
    _, loans_a, payments_a = generate(200, seed=7, as_of=AS_OF)
    _, loans_b, payments_b = generate(200, seed=7, as_of=AS_OF)
    pd.testing.assert_frame_equal(loans_a, loans_b)
    pd.testing.assert_frame_equal(payments_a, payments_b)


def test_loan_ids_are_unique(data):
    _, loans, _ = data
    assert loans["loan_id"].is_unique


def test_credit_scores_are_in_range(data):
    customers, _, _ = data
    assert customers["credit_score"].between(300, 850).all()


def test_active_loans_have_no_charge_off_month(data):
    _, loans, _ = data
    active = loans[loans["status"] == "ACTIVE"]
    assert active["charge_off_month"].isna().all()


def test_charged_off_loans_stop_paying_at_charge_off(data):
    _, loans, payments = data
    charged = loans[loans["status"] == "CHARGED_OFF"]
    payment_counts = payments.groupby("loan_id").size()
    for row in charged.itertuples():
        # A loan charged off in month N should have at most N-1 payment rows
        assert payment_counts.get(row.loan_id, 0) <= row.charge_off_month - 1


def test_missed_payments_have_no_paid_date_and_zero_paid(data):
    _, _, payments = data
    missed = payments[payments["paid_date"].isna()]
    assert (missed["amount_paid"] == 0).all()