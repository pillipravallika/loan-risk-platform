# Databricks notebook source
from pyspark.sql import functions as F

payments = spark.table("workspace.loan_risk.silver_payments")
loans = spark.table("workspace.loan_risk.silver_loans")
customers = spark.table("workspace.loan_risk.silver_customers")

checks = {
    "no_duplicate_payment_ids": payments.groupBy("payment_id").count().filter("count > 1").count() == 0,
    "no_orphan_payments": payments.join(loans, "loan_id", "left_anti").count() == 0,
    "no_orphan_loans": loans.join(customers, "customer_id", "left_anti").count() == 0,
    "valid_state_codes": customers.filter(~F.col("state").rlike("^[A-Z]{2}$")).count() == 0,
    "credit_score_in_range": customers.filter(~F.col("credit_score").between(300, 850)).count() == 0,
    "positive_principal": loans.filter(F.col("principal") <= 0).count() == 0,
    "missing_amount_rate_under_1pct": payments.filter("is_amount_missing").count() / payments.count() < 0.01,
}

for name, passed in checks.items():
    print("PASS" if passed else "FAIL", name)

failed = [name for name, passed in checks.items() if not passed]
if failed:
    raise Exception(f"Data quality checks failed: {failed}")

# COMMAND ----------

