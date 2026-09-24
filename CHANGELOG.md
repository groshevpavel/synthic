# Changelog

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
