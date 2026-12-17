# Loan Risk Data Platform

An end-to-end data engineering project on Azure Databricks. It builds bronze, silver, and gold layers from synthetic loan data, orchestrates them as a job, and blocks bad data with quality checks.

## Architecture

```
Raw CSVs (Unity Catalog Volume)
   → Bronze: Delta tables, raw strings plus load metadata
   → Silver: typed, deduplicated, validated
   → Gold: charge-off rates by vintage, monthly delinquency
```

Databricks Workflows runs the tasks in order: `bronze` → `silver` → `quality_checks`. If a quality check fails, the job fails and the gold tables are not refreshed.

## Data

All data is synthetic. `scripts/generate_synthetic_data.py` creates customers, loans, and payments with a fixed random seed. It also injects known defects so the checks have something to catch:
- About 0.5% duplicate payment rows
- About 0.5% missing payment amounts
- About 2% state codes in lowercase

Results from the seed-42 run:
- 5,000 customers, 5,091 loans, 80,003 payment rows, 79,605 after deduplication
- 6.8% of loans charged off
- All 7 quality checks pass

## Repository layout

```
scripts/      synthetic data generator
src/          Databricks notebooks exported as Python (bronze, silver, quality checks)
requirements.txt
```

## How to run

1. Generate the data locally:
   `python scripts/generate_synthetic_data.py --customers 5000 --seed 42`
2. Upload the three CSVs to `/Volumes/workspace/loan_risk/raw`.
3. Create a Databricks notebook for each file in `src/` and run them as a job in this order: bronze → silver → quality checks.

## Design decisions

- **Medallion layers:** Bronze keeps the source as-is for auditing. Types are cast in silver.
- **Quality gate:** The quality task raises an exception on any failure, so bad data does not reach the gold layer.
- **SCD Type 2 columns on customers:** Added on the first load. Change tracking is not implemented yet.

## Known limitations

- Charge-off rates use original principal and exclude recoveries. Real net charge-off rates use the outstanding balance at charge-off, net of recoveries.
- Loads overwrite each table. Incremental loads with `MERGE` are the next step.
- Workflows is used for orchestration. An Airflow version is planned.

## Next steps

- Incremental loads with Delta `MERGE`
- SCD Type 2 change tracking for customers
- Unit tests with pytest
- Airflow DAG version
- Dashboard on the gold tables

## Dashboard

![Loan risk dashboard](docs/dashboard.png)

Charts on the gold tables: monthly missed and late payment rates, and charge-off rates by vintage and product.