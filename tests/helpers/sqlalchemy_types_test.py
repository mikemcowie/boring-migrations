"""Interim tests for the SQLAlchemy column constructor helper."""

# ruff: noqa: TD002, TD003

import inspect
from typing import cast

import pytest
import sqlalchemy as sa

from tests.helpers.sqlalchemy_types import (
    build_pydantic_factory,
    expand_boolean_coverage,
    inspect_all_constructors,
    inspect_constructor,
    inspect_public_attributes,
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


def test_public_attributes_are_discovered_for_known_special_values() -> None:
    """Public constructor-backed state is discovered with special fields skipped."""
    string_attributes = inspect_public_attributes(
        sqlalchemy_class=cast(
            "type[sa.types.TypeEngine[object]]",
            sa.String,
        ),
    )
    pickle_attributes = inspect_public_attributes(
        sqlalchemy_class=cast(
            "type[sa.types.TypeEngine[object]]",
            sa.PickleType,
        ),
    )

    assert string_attributes == ("collation", "collation_schema", "length")
    assert "pickler" not in pickle_attributes
    assert "comparator" not in pickle_attributes
    assert "protocol" not in pickle_attributes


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


def _coverage_cases() -> tuple[pytest.ParameterSet, ...]:
    cases: list[pytest.ParameterSet] = []
    for seed in (0, 1):
        for constructor in inspect_all_constructors():
            if constructor.pydantic_model is None:
                continue
            factory = build_pydantic_factory(model=constructor.pydantic_model)
            factory.seed_random(seed)
            coverage_instances = expand_boolean_coverage(
                model=constructor.pydantic_model,
                coverage_instances=tuple(factory.coverage()),
            )
            for coverage_instance in coverage_instances:
                keyword_arguments = (
                    f"{name}={value!r}"
                    for name, value in coverage_instance.model_dump().items()
                )
                cases.append(
                    pytest.param(
                        constructor.sqlalchemy_class,
                        coverage_instance,
                        seed,
                        id=(
                            f"{constructor.sqlalchemy_class.__module__}"
                            f".{constructor.sqlalchemy_class.__qualname__}"
                            f"({', '.join(keyword_arguments)})"
                            f"-seed-{seed}"
                        ),
                    )
                )
    return tuple(cases)


@pytest.mark.parametrize(
    ("sqlalchemy_class", "coverage_instance", "seed"),
    _coverage_cases(),
)
def test_polyfactory_constructor_coverage(
    sqlalchemy_class: type,
    coverage_instance: object,
    seed: int,
) -> None:
    """TODO: Replace this exploratory coverage test after the matrix is finalized."""
    assert sqlalchemy_class is not None
    assert coverage_instance is not None
    assert seed in (0, 1)
