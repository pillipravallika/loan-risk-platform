"""Generate synthetic loan, customer and payment data for the portfolio project.

All records are fictional. Some defects are injected on purpose so the
data quality checks in later weeks have something to catch.

Usage:
    python scripts/generate_synthetic_data.py --customers 5000 --seed 42 --as-of 2026-12-01
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

# product: (min_rate, max_rate, term_choices_months, base_default_probability)
PRODUCTS = {
    "auto": (0.055, 0.095, [36, 48, 60, 72], 0.03),
    "personal": (0.095, 0.180, [12, 24, 36, 60], 0.07),
    "card": (0.150, 0.240, [12, 24], 0.10),
}
STATES = ["TX", "CA", "NY", "FL", "IL", "WA", "GA", "OH", "NC", "AZ"]


def monthly_payment(principal: float, annual_rate: float, months: int) -> float:
    r = annual_rate / 12
    return principal * r / (1 - (1 + r) ** -months)


def generate(n_customers: int, seed: int, as_of: pd.Timestamp):
    rng = np.random.default_rng(seed)

    customers = pd.DataFrame({
        "customer_id": [f"C{i:07d}" for i in range(1, n_customers + 1)],
        "state": rng.choice(STATES, n_customers),
        "credit_score": rng.normal(700, 60, n_customers).clip(300, 850).round().astype(int),
        "annual_income": rng.lognormal(11, 0.45, n_customers).round(-2),
    })

    loans, payments = [], []
    loan_seq = 1
    for cust in customers.itertuples(index=False):
        for _ in range(int(rng.integers(0, 3))):  # 0 to 2 loans per customer
            product = str(rng.choice(list(PRODUCTS)))
            lo, hi, terms, base_pd = PRODUCTS[product]
            term = int(rng.choice(terms))
            rate = round(float(rng.uniform(lo, hi)), 4)
            if product == "card":
                principal = round(float(rng.uniform(500, 8000)), 2)
            else:
                principal = round(float(rng.uniform(2000, 40000)), 2)
            orig = as_of - pd.Timedelta(days=int(rng.integers(30, 3 * 365)))
            pmt = monthly_payment(principal, rate, term)
            loan_id = f"L{loan_seq:08d}"

            # Lower credit scores raise default probability
            p_default = float(np.clip(base_pd * (1 + (700 - cust.credit_score) / 200), 0, 0.6))
            months_elapsed = (as_of.year - orig.year) * 12 + (as_of.month - orig.month)
            n_sched = max(0, min(months_elapsed, term))
            default_month = None
            if n_sched > 0 and rng.random() < p_default:
                default_month = int(rng.integers(1, n_sched + 1))

            loans.append({
                "loan_id": loan_id,
                "customer_id": cust.customer_id,
                "product": product,
                "principal": principal,
                "annual_rate": rate,
                "term_months": term,
                "origination_date": orig.date(),
                "monthly_payment": round(pmt, 2),
                "status": "CHARGED_OFF" if default_month else "ACTIVE",
                "charge_off_month": default_month,
            })

            for m in range(1, n_sched + 1):
                if default_month and m >= default_month:
                    break
                due = orig + pd.DateOffset(months=m)
                missed = rng.random() < 0.05
                if rng.random() < 0.04:
                    late_days = int(rng.integers(15, 40))
                else:
                    late_days = int(rng.integers(0, 3))
                payments.append({
                    "payment_id": f"P{len(payments) + 1:010d}",
                    "loan_id": loan_id,
                    "due_date": due.date(),
                    "paid_date": None if missed else (due + pd.Timedelta(days=late_days)).date(),
                    "amount_due": round(pmt, 2),
                    "amount_paid": 0.0 if missed else round(pmt, 2),
                })
            loan_seq += 1

    return customers, pd.DataFrame(loans), pd.DataFrame(payments)


def inject_defects(customers: pd.DataFrame, payments: pd.DataFrame, rng):
    # 2% of states in lowercase (format inconsistency)
    idx = rng.choice(len(customers), size=int(0.02 * len(customers)), replace=False)
    customers.loc[idx, "state"] = customers.loc[idx, "state"].str.lower()

    # 0.5% duplicated payment rows (duplicates)
    dups = payments.sample(frac=0.005, random_state=int(rng.integers(1_000_000)))
    payments = pd.concat([payments, dups], ignore_index=True)

    # 0.5% missing amounts (nulls)
    null_idx = rng.choice(len(payments), size=int(0.005 * len(payments)), replace=False)
    payments.loc[null_idx, "amount_paid"] = np.nan

    return customers, payments


def main():
    parser = argparse.ArgumentParser(description="Generate synthetic loan data")
    parser.add_argument("--customers", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--as-of", default="2026-12-01")
    parser.add_argument("--out", default="data/raw")
    args = parser.parse_args()

    as_of = pd.Timestamp(args.as_of)
    customers, loans, payments = generate(args.customers, args.seed, as_of)
    customers, payments = inject_defects(customers, payments, np.random.default_rng(args.seed + 1))

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    customers.to_csv(out / "customers.csv", index=False)
    loans.to_csv(out / "loans.csv", index=False)
    payments.to_csv(out / "payments.csv", index=False)
    print(f"Wrote {len(customers)} customers, {len(loans)} loans, {len(payments)} payments to {out}")


if __name__ == "__main__":
    main()