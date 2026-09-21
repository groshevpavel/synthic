"""Same seed (and worker_id) must replay the same value stream."""

from __future__ import annotations

from faker import Faker

from synthic import NULL, Generator, field
from synthic.context import GenerationContext
from synthic.fields import FieldMeta
from synthic.markers import FieldMode
from synthic.random import RandomSource
from synthic.strategies import SelfReferenceStrategy
from tests.conftest import User


class _UserGen(Generator):
    __model__ = User

    @field(provider="name")
    def name(self) -> str:
        pass

    @field(provider="email")
    def email(self) -> str:
        pass

    @field(provider="pyint")
    def age(self) -> int:
        pass


class _LocaleUserGen(Generator):
    __model__ = User

    @field(provider="name", locale="de_DE")
    def name(self) -> str:
        pass

    @field(provider="email")
    def email(self) -> str:
        pass


def _user_rows(seed: int, worker_id: int = 0) -> list[tuple[str, str, int]]:
    models = list(_UserGen(how_many=8, seed=seed, worker_id=worker_id).yield_models())
    return [(m.name, m.email, m.age) for m in models]


def test_same_seed_replays_user_rows() -> None:
    assert _user_rows(42) == _user_rows(42)


def test_different_seed_changes_user_rows() -> None:
    assert _user_rows(42) != _user_rows(43)


def test_seed_zero_is_deterministic() -> None:
    assert _user_rows(0) == _user_rows(0)
    assert _user_rows(0) != _user_rows(1)


def test_worker_id_changes_stream() -> None:
    assert _user_rows(42, worker_id=0) != _user_rows(42, worker_id=1)


def test_selfref_parent_ids_replay() -> None:
    meta = FieldMeta(name="parent_id", mode=FieldMode.SELF_REF, null_probability=0.4)
    strategy = SelfReferenceStrategy()

    def parent_ids(seed: int) -> list[object]:
        ctx = GenerationContext(
            random=RandomSource(seed=seed),
            faker=Faker(),
            seed=seed,
            generated_values={"parent_id": []},
        )
        values: list[object] = []
        previous = ctx.generated_values["parent_id"]
        for pk in range(1, 21):
            values.append(strategy.generate(meta, None, ctx))
            previous.append(pk)
        return values

    assert parent_ids(7) == parent_ids(7)
    assert any(value is not NULL for value in parent_ids(7))


def test_locale_switch_is_seeded() -> None:
    def pair(seed: int) -> tuple[str, str]:
        user = _LocaleUserGen(how_many=1, seed=seed).generate_model()
        return user.name, user.email

    assert pair(99) == pair(99)
    english = _UserGen(how_many=1, seed=99).generate_model()
    german = _LocaleUserGen(how_many=1, seed=99).generate_model()
    assert english.name != german.name
