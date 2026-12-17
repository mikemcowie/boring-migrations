"""Serialize and deserialize SQLAlchemy metadata."""

from __future__ import annotations

import inspect
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Self, cast

import sqlalchemy as sa
import sqlalchemy.dialects.postgresql as pg
import sqlalchemy.dialects.sqlite as sl
from pydantic import BaseModel, ConfigDict

from boring_migrations.core.constants import EXCLUDED_COLUMN_TYPE_CLASSES

type JsonValue = (
    bool | int | float | str | list[JsonValue] | Mapping[str, JsonValue] | None
)
type JsonObject = Mapping[str, JsonValue]


type _ColumnType = sa.types.TypeEngine[object]
type _ColumnTypeClass = type[_ColumnType]
type _ColumnTypeFactory = Callable[[], _ColumnType]


@dataclass(frozen=True, kw_only=True)
class TypeSupport:
    """Describe one public SQLAlchemy column type supported by serialization."""

    sqlalchemy_class: _ColumnTypeClass
    constructor: _ColumnTypeFactory
    public_attributes: tuple[str, ...]


def _get_type_constructor(
    *,
    sqlalchemy_class: _ColumnTypeClass,
) -> _ColumnTypeFactory:
    match sqlalchemy_class:
        case _ if sqlalchemy_class is sa.ARRAY:
            return lambda: cast("_ColumnType", sa.ARRAY(sa.Integer()))
        case _ if sqlalchemy_class is pg.ARRAY:
            return lambda: cast("_ColumnType", pg.ARRAY(sa.Integer()))
        case _ if sqlalchemy_class is pg.DOMAIN:
            return lambda: cast(
                "_ColumnType",
                pg.DOMAIN("example_domain", sa.Integer()),
            )
        case _:
            return sqlalchemy_class


def _discover_supported_column_types() -> tuple[_ColumnTypeClass, ...]:
    return tuple(
        dict.fromkeys(
            cast("_ColumnTypeClass", value)
            for namespace in (sa, sl, pg)
            for name, value in vars(namespace).items()
            if not name.startswith("_")
            and inspect.isclass(value)
            and issubclass(value, sa.types.TypeEngine)
            and value not in EXCLUDED_COLUMN_TYPE_CLASSES
            and not inspect.isabstract(cast("_ColumnTypeClass", value))
        )
    )


_PUBLIC_TYPE_ATTRIBUTES: Mapping[_ColumnTypeClass, tuple[str, ...]] = {
    cast("_ColumnTypeClass", sqlalchemy_class): attributes
    for sqlalchemy_class, attributes in (
        (sa.String, ("length", "collation")),
        (sa.Text, ("length", "collation")),
        (sa.Unicode, ("length", "collation")),
        (sa.UnicodeText, ("length", "collation")),
        (sa.DateTime, ("timezone",)),
        (sa.Time, ("timezone",)),
        (sa.Numeric, ("precision", "scale", "asdecimal")),
        (sa.DECIMAL, ("precision", "scale", "asdecimal")),
        (sa.Float, ("precision", "asdecimal", "decimal_return_scale")),
        (sa.DOUBLE, ("precision", "asdecimal", "decimal_return_scale")),
        (sa.JSON, ("none_as_null",)),
        (sa.UUID, ("as_uuid", "native_uuid")),
        (sa.Uuid, ("as_uuid", "native_uuid")),
        (sa.Interval, ("native", "second_precision", "day_precision")),
        (sl.DATE, ("storage_format", "regexp")),
        (sl.DATETIME, ("timezone",)),
        (sl.TIME, ("timezone",)),
        (sl.JSON, ("none_as_null",)),
        (sl.JSONB, ("none_as_null",)),
        (pg.JSON, ("none_as_null",)),
        (pg.JSONB, ("none_as_null",)),
        (pg.TIME, ("timezone", "precision")),
        (pg.TIMESTAMP, ("timezone", "precision")),
        (pg.DOMAIN, ("name", "collation", "not_null")),
    )
}


TYPE_SUPPORT_MATRIX = tuple(
    TypeSupport(
        sqlalchemy_class=sqlalchemy_class,
        constructor=_get_type_constructor(
            sqlalchemy_class=sqlalchemy_class,
        ),
        public_attributes=_PUBLIC_TYPE_ATTRIBUTES.get(
            sqlalchemy_class,
            (),
        ),
    )
    for sqlalchemy_class in _discover_supported_column_types()
)


class _TypePayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    arguments: Mapping[str, JsonValue]

    @classmethod
    def from_sa(
        cls,
        *,
        column_type: sa.types.TypeEngine[object],
    ) -> Self:
        support = next(
            (
                candidate
                for candidate in TYPE_SUPPORT_MATRIX
                if type(column_type) is candidate.sqlalchemy_class
            ),
            None,
        )
        if support is None:
            raise TypeError(type(column_type).__name__)

        arguments: Mapping[str, JsonValue] = {
            name: _json_attribute(value=getattr(column_type, name))
            for name in support.public_attributes
            if hasattr(column_type, name)
        }
        if isinstance(column_type, sa.ARRAY):
            array_type = cast("sa.ARRAY[object]", column_type)
            item_type_value = cast("object", array_type.item_type)
            arguments = {
                **arguments,
                "item_type": cls.from_sa(
                    column_type=cast("_ColumnType", item_type_value),
                ).model_dump(mode="json"),
            }

        return cls(
            name=(
                f"{support.sqlalchemy_class.__module__}"
                f".{support.sqlalchemy_class.__qualname__}"
            ),
            arguments=arguments,
        )

    def to_sa(self) -> sa.types.TypeEngine[object]:
        support = next(
            (
                candidate
                for candidate in TYPE_SUPPORT_MATRIX
                if (
                    f"{candidate.sqlalchemy_class.__module__}"
                    f".{candidate.sqlalchemy_class.__qualname__}"
                )
                == self.name
            ),
            None,
        )
        if support is None:
            raise ValueError(self.name)

        if support.sqlalchemy_class in (sa.ARRAY, pg.ARRAY):
            item_payload = self.arguments.get("item_type")
            if not isinstance(item_payload, Mapping):
                msg = "ARRAY item_type"
                raise ValueError(msg)
            item_type = _TypePayload.model_validate(item_payload).to_sa()
            if support.sqlalchemy_class is pg.ARRAY:
                return cast("_ColumnType", pg.ARRAY(item_type))
            return cast("_ColumnType", sa.ARRAY(item_type))

        return support.constructor()


class _ColumnPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    type: _TypePayload
    nullable: bool
    primary_key: bool

    @classmethod
    def from_sa(
        cls,
        *,
        column: sa.Column[object],
    ) -> Self:
        return cls(
            name=column.name,
            type=_TypePayload.from_sa(column_type=column.type),
            nullable=column.nullable is not False,
            primary_key=column.primary_key,
        )

    def to_sa(self) -> sa.Column[object]:
        return sa.Column(
            self.name,
            self.type.to_sa(),
            nullable=self.nullable,
            primary_key=self.primary_key,
        )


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
            columns=tuple(
                _ColumnPayload.from_sa(column=column) for column in table.columns
            ),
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
            *(column.to_sa() for column in table.columns),
        )

    return metadata


def _json_attribute(*, value: object) -> JsonValue:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, list):
        items = cast("list[object]", value)
        return [_json_attribute(value=item) for item in items]
    if isinstance(value, tuple):
        items = cast("tuple[object, ...]", value)
        return [_json_attribute(value=item) for item in items]
    raise TypeError(type(value).__name__)
