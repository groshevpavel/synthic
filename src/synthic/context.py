"""Typed generation state for a single run."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from faker import Faker
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from .random import RandomSource

if TYPE_CHECKING:
    from .refrigerator import Refrigerator


class GenerationContext:
    """Per-run values: session, RandomSource, seeded Faker, generated PKs."""

    def __init__(
        self,
        *,
        session: Session | AsyncSession | None = None,
        random: RandomSource,
        faker: Faker,
        seed: int | None = None,
        generated_values: dict[str, Any] | None = None,
    ) -> None:
        self.session: Session | AsyncSession | None = session
        self.random = random
        self._default_faker = faker
        self._seed = seed
        self._faker_by_locale: dict[str | None, Faker] = {None: faker}
        self.generated_values = generated_values or {}
        self.refrigerator_cache: dict[type[Any], Refrigerator] = {}

    @property
    def faker(self) -> Faker:
        return self._default_faker

    def faker_for(self, locale: str | None) -> Faker:
        cached = self._faker_by_locale.get(locale)
        if cached is not None:
            return cached
        inst = Faker(locale)
        if self._seed is not None:
            inst.seed_instance(self._seed)
        self._faker_by_locale[locale] = inst
        return inst
