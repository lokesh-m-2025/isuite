"""Data transformation logic."""

from datetime import datetime
from typing import Any

import pandas as pd

from etl.logger import StructuredLogger
from etl.schema import ColumnType, OrderSchema


class TransformationError(Exception):
    """Raised when transformation fails."""

    pass


class DataTransformer:
    """Transforms raw CSV data into target schema."""

    def __init__(self, logger: StructuredLogger):
        self.logger = logger
        self.rejected_records: list[dict[str, Any]] = []

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """Transform DataFrame to target schema.

        Returns DataFrame with valid records; rejected records stored separately.
        """
        if df.empty:
            return df

        valid_rows = []
        self.rejected_records = []

        for idx, row in df.iterrows():
            try:
                valid_row = self._transform_row(row)
                valid_rows.append(valid_row)
            except TransformationError as e:
                self.rejected_records.append(
                    {
                        "row_index": idx,
                        "error": str(e),
                        "raw_data": row.to_dict(),
                    }
                )
                self.logger.warning(
                    f"Rejected row {idx}: {e}",
                    row_index=idx,
                    error=str(e),
                )

        self.logger.record_metric("rejected_record_count", len(self.rejected_records))

        if not valid_rows:
            return pd.DataFrame()

        result = pd.DataFrame(valid_rows)
        # Ensure correct column order and types
        result = result[OrderSchema.get_column_names()]
        return result

    def _transform_row(self, row: pd.Series) -> dict[str, Any]:
        """Transform a single row."""
        transformed = {}

        for col in OrderSchema.COLUMNS:
            if col.name not in row.index:
                if not col.nullable:
                    raise TransformationError(
                        f"Required column '{col.name}' missing"
                    )
                transformed[col.name] = None
                continue

            value = row[col.name]

            # Handle nulls
            if pd.isna(value):
                if not col.nullable:
                    raise TransformationError(
                        f"Column '{col.name}' cannot be null"
                    )
                transformed[col.name] = None
                continue

            # Type conversion
            try:
                transformed[col.name] = self._cast_value(value, col.type, col.name)
            except (ValueError, TypeError) as e:
                raise TransformationError(
                    f"Type conversion failed for '{col.name}': {e}"
                ) from e

        return transformed

    @staticmethod
    def _cast_value(value: Any, target_type: ColumnType, col_name: str) -> Any:
        """Cast value to target type."""
        if target_type == ColumnType.INTEGER:
            return int(value)
        elif target_type == ColumnType.FLOAT:
            return float(value)
        elif target_type == ColumnType.TIMESTAMP:
            if isinstance(value, str):
                return pd.to_datetime(value).isoformat()
            return pd.to_datetime(value).isoformat()
        elif target_type == ColumnType.STRING:
            return str(value).strip()
        elif target_type == ColumnType.BOOLEAN:
            if isinstance(value, bool):
                return value
            if isinstance(value, str):
                return value.lower() in ("true", "1", "yes")
            return bool(value)
        return value
