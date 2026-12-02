"""Snowflake loader."""

import time
from typing import Any

import pandas as pd
import snowflake.connector
from snowflake.connector import ProgrammingError

from etl.config import SnowflakeConfig
from etl.logger import StructuredLogger
from etl.schema import OrderSchema


class SnowflakeLoader:
    """Loads data into Snowflake with retry logic."""

    def __init__(
        self,
        config: SnowflakeConfig,
        logger: StructuredLogger,
        max_retries: int = 3,
        retry_backoff_seconds: int = 5,
    ):
        self.config = config
        self.logger = logger
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds
        self.connection = None

    def connect(self) -> None:
        """Establish Snowflake connection with retry."""
        for attempt in range(1, self.max_retries + 1):
            try:
                self.connection = snowflake.connector.connect(
                    account=self.config.account,
                    user=self.config.user,
                    password=self.config.password,
                    warehouse=self.config.warehouse,
                    database=self.config.database,
                    schema=self.config.schema,
                    role=self.config.role,
                )
                self.logger.info("Connected to Snowflake")
                return
            except Exception as e:
                self.logger.error(
                    f"Snowflake connection failed (attempt {attempt}/{self.max_retries}): {e}",
                    attempt=attempt,
                    error=str(e),
                )
                if attempt < self.max_retries:
                    time.sleep(self.retry_backoff_seconds * attempt)
                else:
                    raise

    def close(self) -> None:
        """Close Snowflake connection."""
        if self.connection:
            self.connection.close()
            self.logger.info("Closed Snowflake connection")

    def create_table_if_not_exists(self) -> None:
        """Create orders table if it doesn't exist."""
        create_sql = """
        CREATE TABLE IF NOT EXISTS orders (
            order_id INTEGER NOT NULL,
            customer_id INTEGER NOT NULL,
            order_date TIMESTAMP NOT NULL,
            amount FLOAT NOT NULL,
            status VARCHAR,
            created_at TIMESTAMP NOT NULL,
            loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
        )
        """
        try:
            cursor = self.connection.cursor()
            cursor.execute(create_sql)
            self.logger.info("Ensured orders table exists")
        except ProgrammingError as e:
            self.logger.error(f"Failed to create table: {e}", error=str(e))
            raise

    def load_full(self, df: pd.DataFrame, processing_date: str) -> int:
        """Load data with full-load semantics (truncate then insert).

        Returns number of rows inserted.
        """
        if df.empty:
            self.logger.warning("No records to load")
            return 0

        try:
            # Truncate existing data for this processing date
            cursor = self.connection.cursor()
            truncate_sql = "TRUNCATE TABLE orders"
            cursor.execute(truncate_sql)
            self.logger.info("Truncated orders table")

            # Insert new data
            rows_inserted = 0
            for idx, row in df.iterrows():
                insert_sql = """
                INSERT INTO orders (order_id, customer_id, order_date, amount, status, created_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                """
                cursor.execute(
                    insert_sql,
                    (
                        row["order_id"],
                        row["customer_id"],
                        row["order_date"],
                        row["amount"],
                        row["status"],
                        row["created_at"],
                    ),
                )
                rows_inserted += 1
                if rows_inserted % 1000 == 0:
                    self.connection.commit()
                    self.logger.info(f"Committed {rows_inserted} rows")

            self.connection.commit()
            self.logger.info(f"Loaded {rows_inserted} rows into orders table")
            self.logger.record_metric("rows_loaded", rows_inserted)
            return rows_inserted

        except Exception as e:
            self.connection.rollback()
            self.logger.error(f"Failed to load data into Snowflake: {e}", error=str(e))
            raise

    def record_processing_metadata(
        self, processing_date: str, status: str, details: dict[str, Any]
    ) -> None:
        """Record pipeline execution metadata."""
        try:
            cursor = self.connection.cursor()
            # Ensure metadata table exists
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS pipeline_execution_log (
                execution_date TIMESTAMP,
                processing_date VARCHAR,
                status VARCHAR,
                total_records INTEGER,
                loaded_records INTEGER,
                rejected_records INTEGER,
                error_message VARCHAR
            )
            """)
            # Insert execution record
            cursor.execute("""
            INSERT INTO pipeline_execution_log
            (execution_date, processing_date, status, total_records, loaded_records, rejected_records, error_message)
            VALUES (CURRENT_TIMESTAMP(), %s, %s, %s, %s, %s, %s)
            """,
            (
                processing_date,
                status,
                details.get("total_records", 0),
                details.get("loaded_records", 0),
                details.get("rejected_records", 0),
                details.get("error_message"),
            ),
            )
            self.connection.commit()
            self.logger.info("Recorded execution metadata")
        except Exception as e:
            self.logger.warning(f"Failed to record metadata: {e}", error=str(e))
