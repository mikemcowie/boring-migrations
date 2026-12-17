"""Demonstrative tests for SQLAlchemy metadata round trips."""

import inspect
import json
from typing import cast
lazy import collections.abc

import pytest
import sqlalchemy as sa
import sqlalchemy.dialects.mssql as ms
import sqlalchemy.dialects.mysql as my
import sqlalchemy.dialects.oracle as or_
import sqlalchemy.dialects.postgresql as pg
import sqlalchemy.dialects.sqlite as sl

from boring_migrations.core.serialization import (
    TYPE_SUPPORT_MATRIX,
    TypeSupport,
    deserialize_metadata,
    serialize_metadata,
)

type ColumnType = sa.types.TypeEngine[object]
type ColumnTypeClass = type[ColumnType]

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


def _discover_column_type_classes() -> collections.abc.Mapping[
    ColumnTypeClass,
    tuple[str, ...],
]:
    public_column_types = tuple(
        (cast("ColumnTypeClass", value), name)
        for namespace in (sa, ms, my, or_, pg, sl)
        for name, value in vars(namespace).items()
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


def test_type_support_matrix_is_exhaustive() -> None:
    """The support matrix contains every discovered public SQLAlchemy column type."""
    discovered = frozenset(_discover_column_type_classes())
    supported = frozenset(support.sqlalchemy_class for support in TYPE_SUPPORT_MATRIX)

    assert supported == discovered


@pytest.mark.parametrize(
    "support",
    TYPE_SUPPORT_MATRIX,
    ids=lambda support: (
        f"{support.sqlalchemy_class.__module__}.{support.sqlalchemy_class.__qualname__}"
    ),
)
def test_json_round_trip(*, support: TypeSupport) -> None:
    """JSON round-trip restores a table with one discovered SQLAlchemy column type.

    TODO: Remove this temporary baseline once Polyfactory coverage can construct
    ARRAY values with a real TypeEngine item type and cover the same narrow case.
    """
    column_type = support.constructor()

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

    changed_attributes = tuple(
        (
            attribute,
            getattr(source_table.c.value.type, attribute),
            getattr(restored_table.c.value.type, attribute),
        )
        for attribute in support.public_attributes
        if hasattr(source_table.c.value.type, attribute)
        and getattr(restored_table.c.value.type, attribute)
        != getattr(source_table.c.value.type, attribute)
    )
    assert not changed_attributes, (
        f"{support.sqlalchemy_class.__name__} public attributes changed "
        "during metadata serialization: "
        + ", ".join(
            f"{attribute}: {original!r} -> {restored!r}"
            for attribute, original, restored in changed_attributes
        )
    )
