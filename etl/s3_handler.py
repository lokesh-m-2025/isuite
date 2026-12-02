"""AWS S3 file operations."""

import json
import time
from io import StringIO

import boto3
import pandas as pd
from botocore.exceptions import BotoCoreError, ClientError

from etl.logger import StructuredLogger


class S3Handler:
    """Handles S3 file reading and writing with retry logic."""

    def __init__(
        self,
        region: str,
        logger: StructuredLogger,
        max_retries: int = 3,
        retry_backoff_seconds: int = 5,
    ):
        self.region = region
        self.logger = logger
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds
        self.s3_client = boto3.client("s3", region_name=region)

    def read_csv(self, s3_path: str) -> pd.DataFrame:
        """Read CSV from S3 with retry logic.

        s3_path format: s3://bucket/path/to/file.csv
        """
        bucket, key = self._parse_s3_path(s3_path)

        for attempt in range(1, self.max_retries + 1):
            try:
                response = self.s3_client.get_object(Bucket=bucket, Key=key)
                df = pd.read_csv(response["Body"])
                self.logger.info(f"Read {len(df)} records from {s3_path}")
                self.logger.record_metric("raw_record_count", len(df))
                return df
            except ClientError as e:
                error_code = e.response["Error"]["Code"]
                if error_code == "NoSuchKey":
                    self.logger.error(
                        f"File not found: {s3_path}",
                        s3_path=s3_path,
                        error=str(e),
                    )
                    raise
                self.logger.warning(
                    f"S3 read failed (attempt {attempt}/{self.max_retries}): {e}",
                    attempt=attempt,
                    s3_path=s3_path,
                    error=str(e),
                )
                if attempt < self.max_retries:
                    time.sleep(self.retry_backoff_seconds * attempt)
                else:
                    raise
            except BotoCoreError as e:
                self.logger.error(
                    f"Botocore error reading S3: {e}",
                    s3_path=s3_path,
                    error=str(e),
                )
                raise

    def write_json(self, s3_path: str, data: dict) -> None:
        """Write JSON to S3 with retry logic."""
        bucket, key = self._parse_s3_path(s3_path)
        json_data = json.dumps(data, indent=2, default=str)

        for attempt in range(1, self.max_retries + 1):
            try:
                self.s3_client.put_object(
                    Bucket=bucket,
                    Key=key,
                    Body=json_data,
                    ContentType="application/json",
                )
                self.logger.info(f"Wrote JSON to {s3_path}")
                return
            except (ClientError, BotoCoreError) as e:
                self.logger.warning(
                    f"S3 write failed (attempt {attempt}/{self.max_retries}): {e}",
                    attempt=attempt,
                    s3_path=s3_path,
                    error=str(e),
                )
                if attempt < self.max_retries:
                    time.sleep(self.retry_backoff_seconds * attempt)
                else:
                    raise

    def write_csv(self, s3_path: str, df: pd.DataFrame) -> None:
        """Write CSV to S3 with retry logic."""
        if df.empty:
            self.logger.info(f"Skipping write to {s3_path}: DataFrame is empty")
            return

        bucket, key = self._parse_s3_path(s3_path)
        csv_buffer = StringIO()
        df.to_csv(csv_buffer, index=False)

        for attempt in range(1, self.max_retries + 1):
            try:
                self.s3_client.put_object(
                    Bucket=bucket,
                    Key=key,
                    Body=csv_buffer.getvalue(),
                    ContentType="text/csv",
                )
                self.logger.info(f"Wrote {len(df)} records to {s3_path}")
                return
            except (ClientError, BotoCoreError) as e:
                self.logger.warning(
                    f"S3 write failed (attempt {attempt}/{self.max_retries}): {e}",
                    attempt=attempt,
                    s3_path=s3_path,
                    error=str(e),
                )
                if attempt < self.max_retries:
                    time.sleep(self.retry_backoff_seconds * attempt)
                else:
                    raise

    @staticmethod
    def _parse_s3_path(s3_path: str) -> tuple[str, str]:
        """Parse s3://bucket/key format."""
        if not s3_path.startswith("s3://"):
            raise ValueError(f"Invalid S3 path format: {s3_path}")
        path_without_prefix = s3_path[5:]
        parts = path_without_prefix.split("/", 1)
        if len(parts) != 2:
            raise ValueError(f"Invalid S3 path format: {s3_path}")
        return parts[0], parts[1]
