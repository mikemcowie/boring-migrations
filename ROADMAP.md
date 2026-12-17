# Roadmap

## 0.0.1 - Basic repository infrastructure (Complete)

* Development packages, linters, type checkers, pre-commit (or rather prek), and a basic CI development pipeline are set up.
* The initial roadmap and design are committed.
* Agent instructions and code standards are set up.

## 0.0.2 - Serialization: Round-trip SQLAlchemy metadata with a wide range of column types and options

Driven by a handful of heavily parameterized tests, we can prove that we can round-trip
SQLAlchemy metadata objects to a serialized form (for example, JSON or YAML) and parse them
back into provably equivalent SQLAlchemy metadata. Specific exceptions to round-trip support
are explicitly accepted in the parameterization scheme when required.

SQLite and PostgreSQL dialect-specific symbols are explicitly supported. MySQL/MariaDB, MSSQL,
Oracle, and other dialects are deferred.

The first round-trip slice covers the public SQLAlchemy column type classes and 0-argument
constructors. Subsequent coverage should expand the serialized representation and tests to
include each supported type's constructor parameters and options, including nested or parameterized
types such as `ARRAY`.
* TODO: Add introspective tests that verify each supported type's constructor parameters and public
  attributes are represented explicitly, including exact argument and attribute allowlists.
* TODO: Replace the temporary 0-argument SQLAlchemy round-trip baseline once Polyfactory coverage
  generates concrete nested types, especially a valid `ARRAY` item type.

## 0.0.3 - Serialization: Round-trip indexes and constraints

The functionality of 0.0.2 is extended to indexes (including dialects), foreign and primary keys,
check constraints, and so on, where 0.0.2 deferred them.

Implicitly generated indexes or constraints (for example, those created by `Column(sa.Text(), index=True)`) are in scope.

## 0.0.4 - Represent schema revisions and transitions

Building on the core state serialization and deserialization functionality, we can represent
database transitions, including:

* creating a schema
* renaming a schema
* deleting a schema
* creating a table with its initial columns/indexes/constraints
* deleting a table
* renaming a table
* adding a column
* changing a column's type to a compatible type
* removing a column
* renaming a column

We also create a rudimentary initial scheme for representing schema history. We can use this
scheme to test and demonstrate executing a sequence of operations that migrates a database
through a series of revisions. The scheme is preliminary and experimental and will be replaced
by a more complete scheme in a later revision.

## 0.0.5 - Represent further schema revisions and transitions

The scheme from 0.0.4 is extended to support the following additional operations:

* creating an index
* renaming an index
* deleting an index
* creating a check constraint
* editing/replacing a check constraint
* deleting a check constraint
* adding a foreign key constraint
* removing a foreign key constraint
* editing/replacing a foreign key constraint


## No specific release target

* Documentation site
* CLI that can be embedded in a wider Typer or Click CLI or run standalone
* PyPI metadata and a trusted publishing pipeline

## 0.1 - Published

The package is published.
