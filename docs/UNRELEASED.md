# Unreleased

Draft notes for the next changelog entry. `CHANGELOG.md` is written in Phase 5.

## Fixed

- Unnamed memory `Ref` cursors take `seed + field index` from schema order, so two foreign keys on the same table do not repeat one sequence. Named `Ref` objects still share one cursor.
- `save(session)` and `AsyncGenerator.save(session)` bind that session for the run, so `Ref(...)` loads from it even when the generator was built without a session.
- A named `Ref` keeps its cursor on the run context (`id(ref)`), so a later run with another session does not reuse the previous cursor.

## Added

- `Field(provider=...)` accepts a Faker method reference (`fake.name`) as well as a string. The callable is normalized to `__name__` when the class is defined and is never called; values come from the seeded Faker.

## Breaking

- Generator fields are `Annotated[..., Field / Ref / SelfRef]`. `@field` without a provider, source, geo, or json marker on a method raises `SynthicConfigError`; use `@derived`.
- `@field(...)` and `@self_reference(...)` remain as deprecated aliases for one minor release and emit `DeprecationWarning`.
- `Refrigerator` and `@field(source=...)` are removed. Foreign keys use `Ref(...)`.
- Async save is `await OrderGen(...).save(async_session)` on the same class. `AsyncGenerator` remains a thin wrapper.
- A declared field that is not a column of `__model__` raises `SynthicConfigError` when the generator class is defined.
- Faker `unique=True` raises `SynthicExhaustedError` when the provider is exhausted. The previous `value_<int>` suffix is gone.
- Self-references read previously generated primary-key values.
- `checkpoint_every <= 0` and `batch_size <= 0` raise `SynthicConfigError` with their own messages. `checkpoint_every` still requires `commit=True`.
- A checkpoint that already committed the last row does not issue an extra empty commit.
