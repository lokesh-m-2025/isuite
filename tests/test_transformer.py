"""Tests for data transformer."""

import unittest
from datetime import datetime
from pathlib import Path

import pandas as pd

from etl.logger import StructuredLogger
from etl.transformer import DataTransformer, TransformationError


class TestDataTransformer(unittest.TestCase):
    """Test suite for DataTransformer."""

    def setUp(self):
        """Set up test fixtures."""
        self.logger = StructuredLogger(
            "test_transformer", Path("logs"), level="DEBUG"
        )
        self.transformer = DataTransformer(self.logger)

    def test_transform_valid_row(self):
        """Test transformation of a valid row."""
        df = pd.DataFrame({
            "order_id": ["123"],
            "customer_id": ["456"],
            "order_date": ["2024-01-15 10:30:00"],
            "amount": ["99.99"],
            "status": ["completed"],
            "created_at": ["2024-01-15 10:30:00"],
        })

        result = self.transformer.transform(df)

        self.assertEqual(len(result), 1)
        self.assertEqual(result.iloc[0]["order_id"], 123)
        self.assertEqual(result.iloc[0]["customer_id"], 456)
        self.assertAlmostEqual(result.iloc[0]["amount"], 99.99)

    def test_transform_missing_required_column(self):
        """Test transformation fails with missing required column."""
        df = pd.DataFrame({
            "customer_id": ["456"],
            "order_date": ["2024-01-15"],
            "amount": ["99.99"],
            "status": ["completed"],
            "created_at": ["2024-01-15"],
        })

        result = self.transformer.transform(df)

        self.assertEqual(len(result), 0)
        self.assertEqual(len(self.transformer.rejected_records), 1)

    def test_transform_null_non_nullable_field(self):
        """Test transformation rejects null in non-nullable field."""
        df = pd.DataFrame({
            "order_id": [None],
            "customer_id": ["456"],
            "order_date": ["2024-01-15"],
            "amount": ["99.99"],
            "status": ["completed"],
            "created_at": ["2024-01-15"],
        })

        result = self.transformer.transform(df)

        self.assertEqual(len(result), 0)
        self.assertEqual(len(self.transformer.rejected_records), 1)

    def test_transform_invalid_type(self):
        """Test transformation rejects invalid data type."""
        df = pd.DataFrame({
            "order_id": ["not_an_int"],
            "customer_id": ["456"],
            "order_date": ["2024-01-15"],
            "amount": ["99.99"],
            "status": ["completed"],
            "created_at": ["2024-01-15"],
        })

        result = self.transformer.transform(df)

        self.assertEqual(len(result), 0)
        self.assertEqual(len(self.transformer.rejected_records), 1)

    def test_transform_mixed_valid_invalid(self):
        """Test transformation processes valid rows and rejects invalid ones."""
        df = pd.DataFrame({
            "order_id": ["123", "invalid"],
            "customer_id": ["456", "789"],
            "order_date": ["2024-01-15", "2024-01-16"],
            "amount": ["99.99", "50.00"],
            "status": ["completed", "pending"],
            "created_at": ["2024-01-15", "2024-01-16"],
        })

        result = self.transformer.transform(df)

        self.assertEqual(len(result), 1)
        self.assertEqual(len(self.transformer.rejected_records), 1)
        self.assertEqual(result.iloc[0]["order_id"], 123)

    def test_transform_empty_dataframe(self):
        """Test transformation of empty DataFrame."""
        df = pd.DataFrame()
        result = self.transformer.transform(df)
        self.assertTrue(result.empty)

    def test_transform_nullable_field_null(self):
        """Test transformation allows null in nullable field."""
        df = pd.DataFrame({
            "order_id": ["123"],
            "customer_id": ["456"],
            "order_date": ["2024-01-15"],
            "amount": ["99.99"],
            "status": [None],
            "created_at": ["2024-01-15"],
        })

        result = self.transformer.transform(df)

        self.assertEqual(len(result), 1)
        self.assertIsNone(result.iloc[0]["status"])


if __name__ == "__main__":
    unittest.main()
