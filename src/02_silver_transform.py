# Databricks notebook source
from pyspark.sql import functions as F

payments_silver = (
    spark.table("workspace.loan_risk.bronze_payments")
    .dropDuplicates(["payment_id"])
    .select(
        "payment_id",
        "loan_id",
        F.to_date("due_date").alias("due_date"),
        F.to_date("paid_date").alias("paid_date"),
        F.col("amount_due").cast("decimal(12,2)").alias("amount_due"),
        F.col("amount_paid").cast("decimal(12,2)").alias("amount_paid"),
    )
    .withColumn("is_missed", F.col("paid_date").isNull())
    .withColumn("is_amount_missing", F.col("amount_paid").isNull())
    .withColumn("days_late", F.datediff("paid_date", "due_date"))
)
payments_silver.write.mode("overwrite").saveAsTable("workspace.loan_risk.silver_payments")
print("silver_rows: ", payments_silver.count())

# COMMAND ----------

customers_silver = (
    spark.table("workspace.loan_risk.bronze_customers")
    .select(
        "customer_id",
        F.upper(F.trim("state")).alias("state"),
        F.col("credit_score").cast("int"),
        F.col("annual_income").cast("decimal(14,2)"),
    )
    .withColumn("valid_from", F.current_date())
    .withColumn("valid_to", F.lit(None).cast("date"))
    .withColumn("is_current", F.lit(True))
)

loans_silver = (
    spark.table("workspace.loan_risk.bronze_loans")
    .select(
        "loan_id",
        "customer_id",
        "product",
        F.col("principal").cast("decimal(14,2)"),
        F.col("annual_rate").cast("decimal(6,4)"),
        F.col("term_months").cast("int"),
        F.to_date("origination_date").alias("origination_date"),
        F.col("monthly_payment").cast("decimal(12,2)"),
        "status",
        F.col("charge_off_month").cast("double").cast("int").alias("charge_off_month"),
    )
)

customers_silver.write.mode("overwrite").saveAsTable("workspace.loan_risk.silver_customers")
loans_silver.write.mode("overwrite").saveAsTable("workspace.loan_risk.silver_loans")

print("customers:", customers_silver.count(), "| distinct states:", customers_silver.select("state").distinct().count())
print("loans:", loans_silver.count())

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC   (SELECT COUNT(*) FROM workspace.loan_risk.silver_payments p
# MAGIC      LEFT ANTI JOIN workspace.loan_risk.silver_loans l ON p.loan_id = l.loan_id) AS orphan_payments,
# MAGIC   (SELECT COUNT(*) FROM workspace.loan_risk.silver_loans l
# MAGIC      LEFT ANTI JOIN workspace.loan_risk.silver_customers c ON l.customer_id = c.customer_id) AS orphan_loans,
# MAGIC   (SELECT COUNT(*) FROM workspace.loan_risk.silver_payments WHERE is_amount_missing) AS missing_amounts,
# MAGIC   (SELECT COUNT(*) FROM workspace.loan_risk.silver_payments WHERE days_late > 30) AS paid_over_30_days_late;
# MAGIC

# COMMAND ----------

gold_vintage = (
    spark.table("workspace.loan_risk.silver_loans")
    .withColumn("vintage_year", F.year("origination_date"))
    .groupBy("vintage_year", "product")
    .agg(
        F.count("*").alias("loan_count"),
        F.sum(F.when(F.col("status") == "CHARGED_OFF", 1).otherwise(0)).alias("charged_off_count"),
        F.sum("principal").alias("original_principal"),
        F.sum(F.when(F.col("status") == "CHARGED_OFF", F.col("principal")).otherwise(0)).alias("charged_off_principal"),
    )
    .withColumn("charge_off_rate", F.round(F.col("charged_off_count") / F.col("loan_count"), 4))
    .withColumn("charge_off_principal_rate", F.round(F.col("charged_off_principal") / F.col("original_principal"), 4))
    .orderBy("vintage_year", "product")
)

gold_vintage.write.mode("overwrite").saveAsTable("workspace.loan_risk.gold_charge_off_by_vintage")
display(gold_vintage)

# COMMAND ----------


gold_monthly = (
    spark.table("workspace.loan_risk.silver_payments")
    .withColumn("due_month", F.date_trunc("month", "due_date").cast("date"))
    .groupBy("due_month")
    .agg(
        F.count("*").alias("payments_due"),
        F.sum(F.when(F.col("is_missed"), 1).otherwise(0)).alias("missed_payments"),
        F.sum(F.when(F.col("days_late") > 30, 1).otherwise(0)).alias("late_over_30_days"),
        F.sum("amount_due").alias("amount_due"),
    )
    .withColumn("missed_rate", F.round(F.col("missed_payments") / F.col("payments_due"), 4))
    .withColumn("late_30_rate", F.round(F.col("late_over_30_days") / F.col("payments_due"), 4))
    .orderBy("due_month")
)

gold_monthly.write.mode("overwrite").saveAsTable("workspace.loan_risk.gold_monthly_delinquency")
display(gold_monthly)

# COMMAND ----------

