"""Interim tests for the SQLAlchemy column constructor helper."""

# ruff: noqa: TD002, TD003

import inspect
from typing import cast

import pytest
import sqlalchemy as sa

from tests.helpers.sqlalchemy_types import (
    build_pydantic_factory,
    inspect_all_constructors,
    inspect_constructor,
)


# TODO: Remove this separate helper test module once the helper is integrated
# into the main exhaustive metadata round-trip matrix.
def test_string_constructor_model_contains_public_parameters() -> None:
    """The String constructor model exposes all normal public parameters."""
    constructor = inspect_constructor(
        sqlalchemy_class=cast(
            "type[sa.types.TypeEngine[object]]",
            sa.String,
        ),
    )

    assert constructor.pydantic_model is not None
    assert set(constructor.pydantic_model.model_fields) == {
        "length",
        "collation",
        "collation_schema",
    }


def test_variadic_constructors_are_reported() -> None:
    """Enum and TupleType remain visibly represented as variadic constructors."""
    constructors = {
        constructor.sqlalchemy_class: constructor
        for constructor in inspect_all_constructors()
    }

    enum_constructor = constructors[cast("type[sa.types.TypeEngine[object]]", sa.Enum)]
    tuple_constructor = constructors[
        cast("type[sa.types.TypeEngine[object]]", sa.TupleType)
    ]

    assert any(
        parameter.kind == inspect.Parameter.VAR_POSITIONAL.name
        for parameter in enum_constructor.parameters
    )
    assert any(
        parameter.kind == inspect.Parameter.VAR_KEYWORD.name
        for parameter in enum_constructor.parameters
    )
    assert any(
        parameter.kind == inspect.Parameter.VAR_POSITIONAL.name
        for parameter in tuple_constructor.parameters
    )


@pytest.mark.parametrize(
    "sqlalchemy_class",
    [
        sa.Enum,
        sa.TupleType,
    ],
)
@pytest.mark.xfail(
    reason="Variadic SQLAlchemy constructor support is deferred",
)
def test_variadic_constructor_has_pydantic_model(
    sqlalchemy_class: type,
) -> None:
    """TODO: Remove this xfail once variadic constructor models are supported."""
    constructor = inspect_constructor(
        sqlalchemy_class=cast(
            "type[sa.types.TypeEngine[object]]",
            sqlalchemy_class,
        ),
    )

    assert constructor.pydantic_model is not None


def test_polyfactory_builds_pydantic_constructor_model() -> None:
    """Polyfactory builds the dynamic String constructor Pydantic model."""
    constructor = inspect_constructor(
        sqlalchemy_class=cast(
            "type[sa.types.TypeEngine[object]]",
            sa.String,
        ),
    )

    assert constructor.pydantic_model is not None
    factory = build_pydantic_factory(model=constructor.pydantic_model)

    built = factory.build()

    assert isinstance(built, constructor.pydantic_model)
