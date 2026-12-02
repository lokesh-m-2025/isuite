# CSV to Snowflake Daily ETL Pipeline

Batch ETL pipeline that loads daily order CSV files from S3 into Snowflake with schema validation, malformed record handling, and full-load semantics.

## How to run this

### 1. Prerequisites

- Python 3.9 or later
- AWS credentials configured (via IAM role, environment variables, or AWS CLI profile)
- Snowflake warehouse, database, and schema already provisioned
- S3 bucket for input CSV files and quarantine/log output
- Network connectivity to both S3 and Snowflake

### 2. Installing dependencies

```bash
pip install -r requirements.txt
```

### 3. Configuring credentials

Copy `.env.example` to `.env` and fill in the values:

```bash
cp .env.example .env
```

Edit `.env` with real values for:
- `SNOWFLAKE_ACCOUNT`
- `SNOWFLAKE_USER`
- `SNOWFLAKE_PASSWORD`
- `AWS_ACCESS_KEY_ID` (if not using IAM role)
- `AWS_SECRET_ACCESS_KEY` (if not using IAM role)

The `.env` file is excluded from git via `.gitignore`, so credentials never commit.

### 4. Running it

```bash
python -m etl.main
```

Optionally override the processing date (defaults to yesterday):

```bash
python -m etl.main --processing-date 2024-01-15
```

Check logs in `logs/` directory and S3 for execution metrics and errors.
