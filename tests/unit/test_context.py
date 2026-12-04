"""GenerationContext: seeded default Faker and locale cache."""

from __future__ import annotations

from faker import Faker

from synthic.context import GenerationContext
from synthic.random import RandomSource


def _ctx(seed: int | None) -> GenerationContext:
    faker = Faker()
    if seed is not None:
        faker.seed_instance(seed)
    return GenerationContext(
        random=RandomSource(seed=seed), faker=faker, seed=seed
    )


def test_faker_for_none_returns_default() -> None:
    ctx = _ctx(1)
    assert ctx.faker_for(None) is ctx.faker


def test_faker_for_locale_is_cached() -> None:
    ctx = _ctx(1)
    first = ctx.faker_for("de_DE")
    assert first is ctx.faker_for("de_DE")
    assert first is not ctx.faker


def test_locale_instances_replay_with_same_seed() -> None:
    left = _ctx(11).faker_for("de_DE").name()
    right = _ctx(11).faker_for("de_DE").name()
    assert left == right


def test_seed_zero_seeds_locale_faker() -> None:
    zero = _ctx(0).faker_for("fr_FR").name()
    again = _ctx(0).faker_for("fr_FR").name()
    other = _ctx(1).faker_for("fr_FR").name()
    assert zero == again
    assert zero != other


def test_unseeded_locale_faker_is_usable() -> None:
    ctx = _ctx(None)
    name = ctx.faker_for("it_IT").name()
    assert isinstance(name, str)
    assert name
