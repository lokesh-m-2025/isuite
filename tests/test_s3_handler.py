"""Tests for S3 handler."""

import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from etl.logger import StructuredLogger
from etl.s3_handler import S3Handler


class TestS3Handler(unittest.TestCase):
    """Test suite for S3Handler."""

    def setUp(self):
        """Set up test fixtures."""
        self.logger = StructuredLogger("test_s3", Path("logs"), level="DEBUG")
        self.handler = S3Handler("us-east-1", self.logger)

    def test_parse_s3_path_valid(self):
        """Test parsing valid S3 path."""
        bucket, key = S3Handler._parse_s3_path("s3://my-bucket/path/to/file.csv")
        self.assertEqual(bucket, "my-bucket")
        self.assertEqual(key, "path/to/file.csv")

    def test_parse_s3_path_invalid_no_prefix(self):
        """Test parsing invalid S3 path without s3:// prefix."""
        with self.assertRaises(ValueError):
            S3Handler._parse_s3_path("my-bucket/file.csv")

    def test_parse_s3_path_invalid_no_key(self):
        """Test parsing invalid S3 path without key."""
        with self.assertRaises(ValueError):
            S3Handler._parse_s3_path("s3://my-bucket")

    @patch("etl.s3_handler.boto3.client")
    def test_write_json(self, mock_boto_client):
        """Test writing JSON to S3."""
        mock_client = MagicMock()
        mock_boto_client.return_value = mock_client
        handler = S3Handler("us-east-1", self.logger)
        handler.s3_client = mock_client

        test_data = {"key": "value", "number": 42}
        handler.write_json("s3://bucket/file.json", test_data)

        mock_client.put_object.assert_called_once()
        call_kwargs = mock_client.put_object.call_args[1]
        self.assertEqual(call_kwargs["Bucket"], "bucket")
        self.assertEqual(call_kwargs["Key"], "file.json")
        self.assertIn("value", call_kwargs["Body"])


if __name__ == "__main__":
    unittest.main()
