"""Shared constants for SQLAlchemy metadata handling."""

import sqlalchemy as sa

EXCLUDED_COLUMN_TYPE_CLASSES = frozenset(
    (
        sa.types.TypeEngine,
        sa.types.TypeDecorator,
        sa.types.UserDefinedType,
        sa.types.Variant,
    )
)
