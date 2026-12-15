# Databricks notebook source
df = spark.read.option("header", True).csv("/Volumes/workspace/loan_risk/raw/customers.csv")
print("rows:", df.count())
df.printSchema()
display(df.limit(5))

# COMMAND ----------

from pyspark.sql import functions as F

base = "/Volumes/workspace/loan_risk/raw/"

for name in ["customers", "loans", "payments"]:

    df = (spark.read.option("header",True).csv(f"{base}/{name}.csv")
    .withColumn("ingested_at", F.current_timestamp())
    .withColumn("_source_file", F.lit(f"{name}.csv"))
    )

    df.write.mode("overwrite").saveAsTable(f"workspace.loan_risk.bronze_{name}")

    print(name, df.count())

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 'customers' AS table_name, COUNT(*) AS row_count FROM workspace.loan_risk.bronze_customers
# MAGIC UNION ALL
# MAGIC SELECT 'loans', COUNT(*) FROM workspace.loan_risk.bronze_loans
# MAGIC UNION ALL
# MAGIC SELECT 'payments', COUNT(*) FROM workspace.loan_risk.bronze_payments;

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT COUNT(*) AS total_rows, COUNT(DISTINCT payment_id) AS unique_payment_ids
# MAGIC FROM workspace.loan_risk.bronze_payments;

# COMMAND ----------

