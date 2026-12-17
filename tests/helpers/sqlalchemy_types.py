"""Test machinery for inspecting SQLAlchemy column constructors."""

import inspect
import itertools
import sys
import typing
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, cast

import sqlalchemy as sa
import sqlalchemy.dialects.mssql as ms
import sqlalchemy.dialects.mysql as my
import sqlalchemy.dialects.oracle as or_
import sqlalchemy.dialects.postgresql as pg
import sqlalchemy.dialects.sqlite as sl
from polyfactory.factories.pydantic_factory import ModelFactory
from pydantic import BaseModel, ConfigDict, create_model

from boring_migrations.core.constants import (
    EXCLUDED_COLUMN_TYPE_CLASSES,
    NON_SERIALIZABLE_TYPE_ATTRIBUTES,
)

type ColumnType = sa.types.TypeEngine[object]
type ColumnTypeClass = type[ColumnType]
type TypeHint = object


class HintCategory(StrEnum):
    """Classify constructor parameter hint resolution."""

    CONCRETE = "concrete"
    MISSING = "missing"
    ANY = "any"
    UNRESOLVED = "unresolved"


@dataclass(frozen=True, kw_only=True)
class HintResolution:
    """Store a resolved constructor parameter hint."""

    category: HintCategory
    hint: TypeHint
    resolved_hint: TypeHint | None


@dataclass(frozen=True, kw_only=True)
class ConstructorParameter:
    """Describe one SQLAlchemy constructor parameter."""

    name: str
    kind: str
    hint_category: HintCategory
    hint: object
    resolved_hint: object | None
    required: bool
    default: object


@dataclass(frozen=True, kw_only=True)
class ColumnConstructor:
    """Describe one SQLAlchemy type constructor and generated Pydantic model."""

    sqlalchemy_class: ColumnTypeClass
    parameters: tuple[ConstructorParameter, ...]
    pydantic_model: type[BaseModel] | None


def discover_column_type_classes() -> tuple[ColumnTypeClass, ...]:
    """Discover public concrete SQLAlchemy column type classes."""
    return tuple(
        dict.fromkeys(
            cast("ColumnTypeClass", value)
            for namespace in (sa, ms, my, or_, pg, sl)
            for name, value in vars(namespace).items()
            if not name.startswith("_")
            and inspect.isclass(value)
            and issubclass(value, sa.types.TypeEngine)
            and value not in EXCLUDED_COLUMN_TYPE_CLASSES
            and not inspect.isabstract(cast("ColumnTypeClass", value))
        )
    )


def inspect_public_attributes(
    *,
    sqlalchemy_class: ColumnTypeClass,
) -> tuple[str, ...]:
    """Inspect constructor parameters backed by public instance state."""
    try:
        instance = sqlalchemy_class()
    except AssertionError, NotImplementedError, TypeError:
        return ()

    constructor_parameters = {
        name
        for name, parameter in inspect.signature(sqlalchemy_class).parameters.items()
        if name != "self"
        and parameter.kind
        not in (
            inspect.Parameter.VAR_POSITIONAL,
            inspect.Parameter.VAR_KEYWORD,
        )
    }
    owned_public_state = {name for name in vars(instance) if not name.startswith("_")}
    return tuple(
        sorted(
            (constructor_parameters & owned_public_state)
            - NON_SERIALIZABLE_TYPE_ATTRIBUTES
        )
    )


def contains_any_hint(hint: object, /) -> bool:
    """Return whether a hint contains typing.Any at any nested position."""
    if hint is Any:
        return True
    return any(
        contains_any_hint(argument)
        for argument in getattr(hint, "__args__", ())
        if argument is not Ellipsis
    )


def resolve_parameter_hint(
    *,
    sqlalchemy_class: ColumnTypeClass,
    parameter: inspect.Parameter,
) -> HintResolution:
    """Resolve one constructor parameter annotation."""
    if parameter.annotation is inspect.Parameter.empty:
        return HintResolution(
            category=HintCategory.MISSING,
            hint=object,
            resolved_hint=None,
        )

    hint = parameter.annotation
    if isinstance(hint, str):
        constructor_module = sys.modules.get(sqlalchemy_class.__module__)
        if constructor_module is None:
            return HintResolution(
                category=HintCategory.UNRESOLVED,
                hint=Any,
                resolved_hint=None,
            )
        try:
            resolved = typing.get_type_hints(
                sqlalchemy_class.__init__,
                globalns=vars(constructor_module),
                localns=vars(sa),
            )
            hint = resolved.get(parameter.name, hint)
        except NameError, TypeError:
            return HintResolution(
                category=HintCategory.UNRESOLVED,
                hint=Any,
                resolved_hint=None,
            )

    if contains_any_hint(hint):
        return HintResolution(category=HintCategory.ANY, hint=Any, resolved_hint=Any)
    try:
        hint_for_pydantic = typing.get_type_hints(
            type(
                "_HintProbe",
                (),
                {"__annotations__": {"value": hint}},
            ),
        )["value"]
    except NameError, TypeError:
        return HintResolution(
            category=HintCategory.UNRESOLVED,
            hint=Any,
            resolved_hint=None,
        )
    return HintResolution(
        category=HintCategory.CONCRETE,
        hint=hint_for_pydantic,
        resolved_hint=hint_for_pydantic,
    )


def inspect_constructor(
    *,
    sqlalchemy_class: ColumnTypeClass,
) -> ColumnConstructor:
    """Inspect and build Pydantic test fields for one SQLAlchemy type."""
    signature_parameters = tuple(
        inspect.signature(sqlalchemy_class).parameters.values()
    )
    parameter_descriptions = tuple(
        (
            parameter,
            resolve_parameter_hint(
                sqlalchemy_class=sqlalchemy_class,
                parameter=parameter,
            ),
        )
        for parameter in signature_parameters
    )
    variadic = any(
        parameter.kind
        in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.VAR_POSITIONAL,
            inspect.Parameter.VAR_KEYWORD,
        )
        for parameter in signature_parameters
    )
    parameters = tuple(
        ConstructorParameter(
            name=parameter.name,
            kind=parameter.kind.name,
            hint_category=resolution.category,
            hint=resolution.hint,
            resolved_hint=resolution.resolved_hint,
            required=parameter.default is inspect.Parameter.empty,
            default=(
                ...
                if parameter.default is inspect.Parameter.empty
                else parameter.default
            ),
        )
        for parameter, resolution in parameter_descriptions
    )
    model_fields: dict[str, Any] = {
        parameter.name: (
            cast("Any", resolution.hint),
            ... if parameter.default is inspect.Parameter.empty else parameter.default,
        )
        for parameter, resolution in parameter_descriptions
        if parameter.kind
        not in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.VAR_POSITIONAL,
            inspect.Parameter.VAR_KEYWORD,
        )
    }

    pydantic_model: type[BaseModel] | None = None
    if model_fields and not variadic:
        pydantic_model = create_model(
            f"{sqlalchemy_class.__name__}Constructor",
            __config__=ConfigDict(arbitrary_types_allowed=True),
            **model_fields,
        )
    elif not model_fields and not variadic:
        pydantic_model = create_model(
            f"{sqlalchemy_class.__name__}Constructor",
            __config__=ConfigDict(arbitrary_types_allowed=True),
        )

    return ColumnConstructor(
        sqlalchemy_class=sqlalchemy_class,
        parameters=parameters,
        pydantic_model=pydantic_model,
    )


def inspect_all_constructors() -> tuple[ColumnConstructor, ...]:
    """Inspect every discovered public SQLAlchemy column constructor."""
    return tuple(
        inspect_constructor(sqlalchemy_class=sqlalchemy_class)
        for sqlalchemy_class in discover_column_type_classes()
    )


def build_pydantic_factory[T: BaseModel](
    *,
    model: type[T],
) -> type[ModelFactory[T]]:
    """Create a Polyfactory factory for a Pydantic constructor model."""
    return cast(
        "type[ModelFactory[T]]",
        ModelFactory.create_factory(model=model),
    )


def expand_boolean_coverage[T: BaseModel](
    *,
    model: type[T],
    coverage_instances: tuple[T, ...],
) -> tuple[T, ...]:
    """Expand coverage instances to include both values for boolean fields."""
    boolean_fields = tuple(
        name for name, field in model.model_fields.items() if field.annotation is bool
    )
    if not boolean_fields:
        return coverage_instances

    expanded: list[T] = []
    seen: set[frozenset[tuple[str, Any]]] = set()
    for instance in coverage_instances:
        for values_for_fields in itertools.product(
            (False, True), repeat=len(boolean_fields)
        ):
            values = instance.model_dump()
            candidate = model.model_validate(
                {
                    **values,
                    **dict(zip(boolean_fields, values_for_fields, strict=True)),
                }
            )
            signature = frozenset(candidate.model_dump().items())
            if signature not in seen:
                seen.add(signature)
                expanded.append(candidate)
    return tuple(expanded)
