"""Schema definition and validation."""

from dataclasses import dataclass
from enum import Enum


class ColumnType(str, Enum):
    """Supported column data types."""

    STRING = "STRING"
    INTEGER = "INTEGER"
    FLOAT = "FLOAT"
    TIMESTAMP = "TIMESTAMP"
    BOOLEAN = "BOOLEAN"


@dataclass
class Column:
    """Column definition."""

    name: str
    type: ColumnType
    nullable: bool = True
    description: str = ""


class OrderSchema:
    """Order CSV schema definition."""

    COLUMNS = [
        Column("order_id", ColumnType.INTEGER, nullable=False),
        Column("customer_id", ColumnType.INTEGER, nullable=False),
        Column("order_date", ColumnType.TIMESTAMP, nullable=False),
        Column("amount", ColumnType.FLOAT, nullable=False),
        Column("status", ColumnType.STRING, nullable=True),
        Column("created_at", ColumnType.TIMESTAMP, nullable=False),
    ]

    @classmethod
    def get_column_names(cls) -> list[str]:
        return [col.name for col in cls.COLUMNS]

    @classmethod
    def get_column_by_name(cls, name: str) -> Column | None:
        for col in cls.COLUMNS:
            if col.name == name:
                return col
        return None
