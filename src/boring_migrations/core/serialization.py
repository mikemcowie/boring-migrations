"""Serialize and deserialize SQLAlchemy metadata."""

from __future__ import annotations

import sqlalchemy as sa
from pydantic import BaseModel, ConfigDict

type JsonValue = (
    bool | int | float | str | list[JsonValue] | dict[str, JsonValue] | None
)
type JsonObject = dict[str, JsonValue]


class _ColumnPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    type: str
    length: int | None = None
    nullable: bool
    primary_key: bool


class _TablePayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    columns: tuple[_ColumnPayload, ...]


class _MetadataPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    tables: tuple[_TablePayload, ...]


def serialize_metadata(*, metadata: sa.MetaData) -> JsonObject:
    """Serialize SQLAlchemy metadata into a JSON-compatible mapping.

    Args:
        metadata: SQLAlchemy metadata to serialize.

    Returns:
        A JSON-compatible mapping containing the supported metadata state.
    """
    tables = tuple(
        _TablePayload(
            name=table.name,
            columns=tuple(_serialize_column(column=column) for column in table.columns),
        )
        for table in metadata.tables.values()
    )
    return _MetadataPayload(tables=tables).model_dump(mode="json")


def deserialize_metadata(*, payload: JsonObject) -> sa.MetaData:
    """Deserialize SQLAlchemy metadata from a JSON-compatible mapping.

    Args:
        payload: JSON-compatible metadata mapping to deserialize.

    Returns:
        SQLAlchemy metadata reconstructed from the payload.
    """
    serialized = _MetadataPayload.model_validate(payload)
    metadata = sa.MetaData()

    for table in serialized.tables:
        sa.Table(
            table.name,
            metadata,
            *(_deserialize_column(payload=column) for column in table.columns),
        )

    return metadata


def _serialize_column(*, column: sa.Column[object]) -> _ColumnPayload:
    if isinstance(column.type, sa.Integer):
        type_name = "integer"
        length = None
    elif isinstance(column.type, sa.String):
        type_name = "string"
        length = column.type.length
    elif isinstance(column.type, sa.Boolean):
        type_name = "boolean"
        length = None
    else:
        raise TypeError(type(column.type).__name__)

    return _ColumnPayload(
        name=column.name,
        type=type_name,
        length=length,
        nullable=column.nullable is not False,
        primary_key=column.primary_key,
    )


def _deserialize_column(*, payload: _ColumnPayload) -> sa.Column[object]:
    if payload.type == "integer":
        column_type: object = sa.Integer()
    elif payload.type == "string":
        column_type = sa.String(length=payload.length)
    elif payload.type == "boolean":
        column_type = sa.Boolean()
    else:
        raise ValueError(payload.type)

    return sa.Column(
        payload.name,
        column_type,
        nullable=payload.nullable,
        primary_key=payload.primary_key,
    )
