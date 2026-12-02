"""Configuration management."""

import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@dataclass
class SnowflakeConfig:
    """Snowflake connection configuration."""

    account: str
    user: str
    password: str
    warehouse: str
    database: str
    schema: str
    role: str = "SYSADMIN"

    @classmethod
    def from_env(cls) -> "SnowflakeConfig":
        return cls(
            account=os.getenv("SNOWFLAKE_ACCOUNT"),
            user=os.getenv("SNOWFLAKE_USER"),
            password=os.getenv("SNOWFLAKE_PASSWORD"),
            warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
            database=os.getenv("SNOWFLAKE_DATABASE"),
            schema=os.getenv("SNOWFLAKE_SCHEMA"),
        )


@dataclass
class S3Config:
    """AWS S3 configuration."""

    region: str
    bucket_input: str
    bucket_logs: str
    input_path_pattern: str

    @classmethod
    def from_env(cls) -> "S3Config":
        return cls(
            region=os.getenv("AWS_REGION", "us-east-1"),
            bucket_input=os.getenv("S3_BUCKET_INPUT"),
            bucket_logs=os.getenv("S3_BUCKET_LOGS"),
            input_path_pattern=os.getenv(
                "S3_INPUT_PATH_PATTERN", "orders/{YYYY}/{MM}/{DD}/orders.csv"
            ),
        )


@dataclass
class PipelineConfig:
    """Pipeline execution configuration."""

    processing_date: datetime
    max_retries: int
    retry_backoff_seconds: int
    log_level: str
    log_dir: Path
    snowflake: SnowflakeConfig
    s3: S3Config

    @classmethod
    def from_env(cls, processing_date: datetime | None = None) -> "PipelineConfig":
        if processing_date is None:
            processing_date = datetime.utcnow().replace(
                hour=0, minute=0, second=0, microsecond=0
            ) - timedelta(days=1)

        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)

        return cls(
            processing_date=processing_date,
            max_retries=int(os.getenv("MAX_RETRIES", "3")),
            retry_backoff_seconds=int(os.getenv("RETRY_BACKOFF_SECONDS", "5")),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            log_dir=log_dir,
            snowflake=SnowflakeConfig.from_env(),
            s3=S3Config.from_env(),
        )

    def get_input_s3_path(self) -> str:
        """Resolve input S3 path for the processing date."""
        pattern = self.s3.input_path_pattern
        pattern = pattern.replace("{YYYY}", self.processing_date.strftime("%Y"))
        pattern = pattern.replace("{MM}", self.processing_date.strftime("%m"))
        pattern = pattern.replace("{DD}", self.processing_date.strftime("%d"))
        return f"s3://{self.s3.bucket_input}/{pattern}"

    def get_quarantine_s3_path(self, filename: str) -> str:
        """Get S3 path for quarantined records."""
        date_str = self.processing_date.strftime("%Y/%m/%d")
        return f"s3://{self.s3.bucket_logs}/quarantine/{date_str}/{filename}"

    def get_execution_log_s3_path(self) -> str:
        """Get S3 path for execution log."""
        date_str = self.processing_date.strftime("%Y/%m/%d")
        timestamp = datetime.utcnow().strftime("%H%M%S")
        return f"s3://{self.s3.bucket_logs}/execution_logs/{date_str}/execution_{timestamp}.json"
