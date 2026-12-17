# Agent Instructions

## Scope

These instructions apply to the entire repository. Read the relevant requirements
before changing code:

- [ROADMAP.md](ROADMAP.md) for implementation phases and milestones.
- [DESIGN.md](DESIGN.md) for the current product concept and architectural direction.
- [pyproject.toml](pyproject.toml) for the supported Python version and tool configuration.

Keep plans and implementation aligned with these documents. Update directly related
documentation when behavior or public interfaces change.

## Project Focus

This project is a database migration library for SQLAlchemy.

### Implementation Sequence

Implementation priority is intentionally staged:

1. Serialize and deserialize SQLAlchemy metadata.
2. Represent schema transitions as serializable operations.
3. Add application-level features such as CLI and SDK workflows.

Do not implement later application features unless the requested work explicitly
requires them. Do not let CLI or database execution assumptions drive foundational
state or transition APIs.

## Environment

### Toolchain

- Run Python commands through `uv`.
- Target Python 3.15.
- Use Ruff for linting and formatting.
- Use Pyright in strict mode for type checking.
- Use pytest for tests.

### Common Commands

Common commands:

```shell
uv run pytest
make lint
```

### Dependencies

Do not add dependencies without a manifest change and a clear requirement for the
change. Prefer the existing toolchain and standard library before adding packages.

## Repository Layout

- `src/boring_migrations/` contains the implementation package.
- `src/boring_migrations/core/` defines the IO-free core domain model and core
  functional logic.
- `tests/` contains the test suite.
- `ROADMAP.md` contains milestones.
- `DESIGN.md` contains the current design concept.

Keep source and test names aligned with the package structure.

## Public API

- The package's genuine external API consists of the symbols exported from the root
  `boring_migrations/__init__.py`.
- Symbols outside that export surface are internal shared implementation details,
  even if they do not use a leading underscore.
- Apply normal Python underscore conventions: a leading underscore identifies an
  implementation-only symbol within the scope that defines it.

## Working Practices

### Change Discipline

- Read enough context before editing.
- Make focused, complete changes; avoid unrelated cleanup.
- Preserve existing behavior unless the request intentionally changes it.
- If session instructions conflict with planning or guidance documents, offer to
  update the relevant documents so repository guidance matches the intended direction.
- Follow existing code patterns once they exist.
- Do not duplicate state or transition logic across modules.
- Prefer explicit models and typed interfaces over loose dictionaries and `Any`.

### Error Handling and Scope

- Preserve unknown or unsupported information explicitly instead of silently dropping it.
- Surface errors and ambiguity rather than using success-shaped fallbacks.
- Do not invent database, SQLAlchemy, or migration semantics that the design has not
  established.

### Metaprogramming

- Metaprogramming is permitted where SQLAlchemy's dynamic APIs require it or where
  tests need provably exhaustive configuration.
- Give metaprogramming functions strongly typed boundaries and robust tests.
  Common uses include discovering subclasses across modules and inspecting type
  hints to construct exhaustive test matrices.
- Prefer `TypeVar` and public base classes or protocols for metaprogramming type
  boundaries. Avoid casts and `Any` unless the dynamic API has no valid typed
  alternative.
- Respect SQLAlchemy's public/private boundaries. Never rely on private functions,
  methods, or attributes, even if doing so would enable additional functionality.

### Completion Validation

Before claiming completion:

- Run the smallest tests that cover the changed behavior.
- Run the relevant lint, format, and type-check commands.
- Inspect the final diff.
- State any validation that could not be completed.

## Python Style

### Domain Modeling

- Use a type-centric style:
  - Define core domain entities with frozen dataclasses, `NamedTuple`s, or Pydantic
    models.
  - Define natural transitions between entities with object or class methods when
    they form a clear grammatical unit.
  - Use bare functions for orchestration that is not naturally centered on one entity.

### Collection Types

- Use the narrowest collection annotation that describes the required interface:
  - Prefer `Mapping` over `MutableMapping` or `dict`.
  - Prefer `Iterable` over `Sequence` over `MutableSequence`, tuple, or list when
    the operation only requires those capabilities.
  - Favor immutable return types and representations; mutable objects annotated as
    immutable collection types are acceptable only as implementation details.
- Prefer comprehensions that produce immutable objects over loops that accumulate
  into mutable objects.

### Formatting and APIs

- Add annotations to public and internal functions and variables where useful.
- Use Google-style docstrings for public APIs.
- Use descriptive names and short, focused functions.
- Prefer immutable or copy-safe state representations for serialized metadata.
- Avoid mutable default arguments and broad exception handlers.
- Use `pathlib` for filesystem paths.
- Keep import groups sorted through Ruff.
- Use `Protocol`, dataclasses, or equivalent types only when they clarify the model.
- Define dataclasses as `frozen=True, kw_only=True` unless a framework or existing
  API explicitly requires another form.
- Prefer Python 3.12+ `type` aliases over `typing.TypeAlias`.
- Directly reference self-recursive type aliases in Python 3.12+; do not use
  stringified annotations solely to satisfy recursion.
- Use Pydantic models for domain entities that cross JSON or YAML boundaries.
- Use Pydantic validation and serialization instead of implementing custom
  safe-deserialization or safe-serialization logic for domain entities.
- Import SQLAlchemy as `import sqlalchemy as sa`.
- Import dialect modules by convention:
  - PostgreSQL: `import sqlalchemy.dialects.postgresql as pg`
  - MySQL/MariaDB: `import sqlalchemy.dialects.mysql as my`
  - SQLite: `import sqlalchemy.dialects.sqlite as sl`
  - Use the two-letter lowercase dialect-name alias for other dialect modules.
- Import SQLAlchemy modules normally except for `sqlalchemy` itself and dialect modules.
- Make function arguments keyword-only unless a positional form creates natural
  grammar or a framework requires positional arguments. Boolean parameters must
  always be keyword-only.
- Limit parameter defaults to the public API surface. Keep internal parameters
  explicit, and do not add defaults to internal DTO fields such as dataclass or
  `NamedTuple` fields.

Match project formatting; do not manually reformat unrelated files.

## Testing

### Test Structure

- Put tests under `tests/`.
- For complex test helpers, put their tests in an immediately adjacent file using
  the `_test.py` suffix, for example `sqlalchemy_types_test.py` beside
  `sqlalchemy_types.py`.
- Test complex test helpers in their own module; this is recommended in itself
  rather than relying only on indirect coverage through tests that use them.
- Assert function or method return values, or user-relevant observable state.
- Never use mocks or spies.
- Never assert internal system side effects unless they are directly observable by
  the user.
- Add a focused test for each behavior or edge case introduced or changed.
- Keep fixtures and helper models small and reusable.
- Do not assert implementation details when observable behavior is more meaningful.
- Use descriptive test names that state the scenario and expected outcome.
- Prefer short test names; put detailed behavioral context in the test docstring.

### Coverage Strategy

- Parameterize tests across all supported dialects.
- Build and test as much functionality as possible without issuing SQL.
- For speed, primarily run integration tests against SQLite.
- Use Testcontainers for integration validation against non-SQLite dialects
  when those dialects need to be tested explicitly.
- Docker is not required for the default SQLite test suite.
- Use the Testcontainers library with session-scoped database container fixtures.
- Create a function-scoped clean database for each test.

### Serialization and Metadata

- Prefer round-trip tests for serializable state and transitions.
- Test equivalence of SQLAlchemy metadata explicitly, including exceptions and
  dialect-specific cases.

Tests should fail for the requested behavior rather than merely rechecking constants
or restating implementation code.

## Git and Files

- Do not amend existing commits unless explicitly requested.
- Do not reset or discard work without explicit approval.
- Use Conventional Commit formatting when asked to create a commit.
- When working on a non-main branch, offer to rewrite commit history before merging
  to main to strengthen the development narrative. This may include squashing,
  reordering, splitting, or rewording commits.
- Only create commits or pull requests when explicitly requested.
- Do not create planning or scratch documents unless they are required for the task.
- Keep generated artifacts and local environments out of version control.
- Add or update tests with implementation changes whenever practical.
- Never copy secrets or credentials into source, tests, fixtures, or configuration.
