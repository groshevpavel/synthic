# Changelog

## Unreleased

### Added

- Experimental `synthic codegen --models pkg.models` emits `Generator` classes from existing SQLAlchemy models. Foreign keys become `Ref` or `SelfRef`. Guessed providers are marked `# TODO`.
- Codegen includes a parent class from another module of the same registry. `--on-missing-parent warn` emits a plain field and a warning when that class is not imported; the default is an error.
- Experimental `synthic run FILE --database-url URL` executes those classes in foreign-key order. The default is flush only; `--commit` persists.
- `Field(nullable=True, null_probability=...)` emits NULL before the provider. The roll uses the seeded random source. `0.0` never emits NULL. Codegen sets `null_probability=0.1` on nullable columns. Self-references keep their own null rule.

### Changed

- The minimum SQLAlchemy version is now 2.0.36: the first release that supports Python 3.13, and the CI matrix tests that floor on both Pythons. Codegen uses `Table.autoincrement_column`, public since well before 2.0.36 but missing in 2.0.0.

### Fixed

- Codegen resolves a foreign key whose target string omits the schema against the referring table's schema, so a schema-qualified table's `survey_name`-style foreign key becomes `Ref` instead of a false "model that is not imported".
- COPY writes a PostgreSQL array literal when the column is `ARRAY`. JSON columns stay JSON.
- COPY targets `schema.table` when the SQLAlchemy table has a schema. Async COPY passes that schema to asyncpg.
- A Faker `date` / datetime string is coerced to `datetime.date` or `datetime.datetime` when the column type requires it, so asyncpg accepts the value.
- Codegen emits `pybool` for an `is_*` column only when the column type is boolean. An integer keeps `pyint`.
- Codegen generates composite and non-integer primary keys. A single integer primary key is still left for the database.
- A bare annotation uses a default Faker provider: `int` is `pyint`, `float` is `pyfloat`, `bool` is `pybool`, `str` is `word`, `datetime` is `date_time_this_year`, and `date` is `date`. Codegen writes that short form when the column is not nullable, not unique, and the provider was not guessed from the name.
- Codegen maps a UUID column to the `uuid4` provider with a `UUID` annotation and a `from uuid import UUID` import; a bare `x: UUID` uses the same provider.
- A single-column primary key that is not database-filled is emitted with `unique=True` and never `null_probability`, so a string natural key does not collide or insert NULL. A composite primary key is left per-column.

## 0.1.0 — 2026-09-23

First release. The notes below are the behavior of this version.

### Added

- `Field(provider=...)` accepts a Faker method reference (`fake.name`) as well as a string. The callable is normalized to `__name__` when the class is defined and is never called; values come from the seeded Faker.
- `await Generator.save(async_session)` writes through an `AsyncSession`. Generation of values stays synchronous.

### Fixed

- Unnamed memory `Ref` cursors take `seed + field index` from schema order, so two foreign keys on the same table do not repeat one sequence. Named `Ref` objects still share one cursor.
- `save(session)` binds that session for the run, so `Ref(...)` loads from it even when the generator was built without a session.
- A named `Ref` keeps its cursor on the run context (`id(ref)`), so a later run with another session does not reuse the previous cursor.

### Breaking

- Generator fields are `Annotated[..., Field / Ref / SelfRef]`. `@field` without a provider, geo, or json marker on a method raises `SynthicConfigError`; use `@derived`.
- `@field(...)` and `@self_reference(...)` remain as deprecated aliases for one minor release and emit `DeprecationWarning`.
- `Refrigerator` and `@field(source=...)` are not part of the public API. Foreign keys use `Ref(...)`.
- `AsyncGenerator` is removed. The only async entry is `await OrderGen(...).save(async_session)` on the same class.
- A declared field that is not a column of `__model__` raises `SynthicConfigError` when the generator class is defined.
- Faker `unique=True` raises `SynthicExhaustedError` when the provider is exhausted. The previous `value_<int>` suffix is gone.
- Self-references read previously generated primary-key values.
- `checkpoint_every <= 0` and `batch_size <= 0` raise `SynthicConfigError` with their own messages. `checkpoint_every` still requires `commit=True`.
- A checkpoint that already committed the last row does not issue an extra empty commit.
