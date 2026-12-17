"""Demonstrative tests for SQLAlchemy metadata round trips."""

import json

import sqlalchemy as sa

from boring_migrations.core.serialization import (
    deserialize_metadata,
    serialize_metadata,
)


def test_json_round_trip() -> None:
    """JSON round-trip restores the basic table and column metadata."""
    name_length = 100
    source = sa.MetaData()
    sa.Table(
        "users",
        source,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=name_length), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
    )

    serialized = serialize_metadata(source)
    json_payload = json.dumps(serialized)
    restored = deserialize_metadata(json.loads(json_payload))

    source_table = source.tables["users"]
    restored_table = restored.tables["users"]

    assert restored_table.name == source_table.name
    assert list(restored_table.c.keys()) == list(source_table.c.keys())
    assert isinstance(restored_table.c.id.type, sa.Integer)
    assert isinstance(restored_table.c.name.type, sa.String)
    assert restored_table.c.name.type.length == name_length
    assert restored_table.c.name.nullable is False
    assert isinstance(restored_table.c.active.type, sa.Boolean)
    assert restored_table.c.id.primary_key is True
