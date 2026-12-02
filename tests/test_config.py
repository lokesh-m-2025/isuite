"""Tests for configuration."""

import os
import unittest
from datetime import datetime
from pathlib import Path

from etl.config import PipelineConfig, S3Config, SnowflakeConfig


class TestSnowflakeConfig(unittest.TestCase):
    """Test suite for SnowflakeConfig."""

    def test_snowflake_config_from_env(self):
        """Test SnowflakeConfig loads from environment."""
        os.environ["SNOWFLAKE_ACCOUNT"] = "test_account"
        os.environ["SNOWFLAKE_USER"] = "test_user"
        os.environ["SNOWFLAKE_PASSWORD"] = "test_password"
        os.environ["SNOWFLAKE_WAREHOUSE"] = "test_warehouse"
        os.environ["SNOWFLAKE_DATABASE"] = "test_database"
        os.environ["SNOWFLAKE_SCHEMA"] = "test_schema"

        config = SnowflakeConfig.from_env()

        self.assertEqual(config.account, "test_account")
        self.assertEqual(config.user, "test_user")
        self.assertEqual(config.warehouse, "test_warehouse")


class TestS3Config(unittest.TestCase):
    """Test suite for S3Config."""

    def test_s3_config_from_env(self):
        """Test S3Config loads from environment."""
        os.environ["AWS_REGION"] = "us-west-2"
        os.environ["S3_BUCKET_INPUT"] = "input-bucket"
        os.environ["S3_BUCKET_LOGS"] = "logs-bucket"
        os.environ["S3_INPUT_PATH_PATTERN"] = "orders/{YYYY}/{MM}/{DD}/data.csv"

        config = S3Config.from_env()

        self.assertEqual(config.region, "us-west-2")
        self.assertEqual(config.bucket_input, "input-bucket")
        self.assertEqual(config.bucket_logs, "logs-bucket")


class TestPipelineConfig(unittest.TestCase):
    """Test suite for PipelineConfig."""

    def setUp(self):
        """Set up environment variables."""
        os.environ["SNOWFLAKE_ACCOUNT"] = "test_account"
        os.environ["SNOWFLAKE_USER"] = "test_user"
        os.environ["SNOWFLAKE_PASSWORD"] = "test_password"
        os.environ["SNOWFLAKE_WAREHOUSE"] = "test_warehouse"
        os.environ["SNOWFLAKE_DATABASE"] = "test_database"
        os.environ["SNOWFLAKE_SCHEMA"] = "test_schema"
        os.environ["AWS_REGION"] = "us-east-1"
        os.environ["S3_BUCKET_INPUT"] = "input-bucket"
        os.environ["S3_BUCKET_LOGS"] = "logs-bucket"

    def test_get_input_s3_path(self):
        """Test S3 path resolution with date placeholders."""
        processing_date = datetime(2024, 1, 15)
        config = PipelineConfig.from_env(processing_date)

        s3_path = config.get_input_s3_path()

        self.assertIn("2024", s3_path)
        self.assertIn("01", s3_path)
        self.assertIn("15", s3_path)

    def test_get_quarantine_s3_path(self):
        """Test quarantine path generation."""
        processing_date = datetime(2024, 1, 15)
        config = PipelineConfig.from_env(processing_date)

        quarantine_path = config.get_quarantine_s3_path("rejected.json")

        self.assertIn("quarantine", quarantine_path)
        self.assertIn("2024/01/15", quarantine_path)
        self.assertIn("rejected.json", quarantine_path)


if __name__ == "__main__":
    unittest.main()
