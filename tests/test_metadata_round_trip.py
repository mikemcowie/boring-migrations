"""Demonstrative tests for SQLAlchemy metadata round trips."""

import inspect
import json
from collections.abc import Callable
from typing import cast

import pytest
import sqlalchemy as sa

from boring_migrations.core.serialization import (
    deserialize_metadata,
    serialize_metadata,
)

type ColumnType = sa.types.TypeEngine[object]
type ColumnTypeClass = type[ColumnType]
type ColumnTypeFactory = Callable[[], ColumnType]

EXCLUDED_COLUMN_TYPE_CLASSES = frozenset(
    (
        sa.types.TypeEngine,
        sa.types.TypeDecorator,
        sa.types.UserDefinedType,
        sa.types.Variant,
    )
)


def _is_public_column_type(*, name: str, value: object) -> bool:
    if name.startswith("_") or not inspect.isclass(value):
        return False
    if not issubclass(value, sa.types.TypeEngine):
        return False
    column_type_class = cast("ColumnTypeClass", value)
    return (
        column_type_class not in EXCLUDED_COLUMN_TYPE_CLASSES
        and not inspect.isabstract(column_type_class)
    )


def _discover_column_type_classes() -> dict[ColumnTypeClass, tuple[str, ...]]:
    public_column_types = tuple(
        (cast("ColumnTypeClass", value), name)
        for name, value in vars(sa).items()
        if _is_public_column_type(name=name, value=value)
    )
    return {
        column_type: tuple(
            sorted(
                name
                for candidate, name in public_column_types
                if candidate is column_type
            )
        )
        for column_type, _ in public_column_types
    }


def _column_type_parameters() -> tuple[pytest.ParameterSet, ...]:
    return tuple(
        pytest.param(
            column_type,
            id="_".join(names),
        )
        for column_type, names in _discover_column_type_classes().items()
    )


def _column_type_factories() -> dict[ColumnTypeClass, ColumnTypeFactory]:
    return {
        cast("ColumnTypeClass", sa.ARRAY): lambda: cast(
            "ColumnType",
            sa.ARRAY(sa.Integer()),
        ),
    }


@pytest.mark.parametrize("column_type_class", _column_type_parameters())
def test_json_round_trip(column_type_class: ColumnTypeClass) -> None:
    """JSON round-trip restores a table with one discovered SQLAlchemy column type."""
    factory = _column_type_factories().get(column_type_class)
    column_type = factory() if factory is not None else column_type_class()

    source = sa.MetaData()
    sa.Table(
        "type_round_trip",
        source,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("value", column_type, nullable=False),
    )

    serialized = serialize_metadata(metadata=source)
    json_payload = json.dumps(serialized)
    restored = deserialize_metadata(payload=json.loads(json_payload))

    source_table = source.tables["type_round_trip"]
    restored_table = restored.tables["type_round_trip"]

    assert restored_table.name == source_table.name
    assert list(restored_table.c.keys()) == list(source_table.c.keys())
    assert restored_table.c.id.primary_key is True
    assert restored_table.c.value.nullable is False
    assert type(restored_table.c.value.type) is type(source_table.c.value.type)
