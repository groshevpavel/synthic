"""Seeded randomness. Stream is seed + worker_id, never threading.get_ident()."""

from __future__ import annotations

import random
import threading
from typing import TypeVar

T = TypeVar("T")


class RandomSource:
    """Thread-local RNG whose seed is ``seed + worker_id``.

    The same ``(seed, worker_id)`` pair reproduces the same single-threaded
    stream. Parallel workers must pass distinct ``worker_id`` values. Sharing
    one instance across threads gives each thread its own RNG with that same
    derived seed — they replay the stream independently, they do not split it.
    """

    def __init__(self, seed: int | None = None, *, worker_id: int = 0) -> None:
        self._seed = seed
        self._worker_id = worker_id
        self._local = threading.local()

    def _derived_seed(self) -> int | None:
        if self._seed is None:
            return None

        return self._seed + self._worker_id

    def _get_rng(self) -> random.Random:
        rng = getattr(self._local, "rng", None)
        if isinstance(rng, random.Random):
            return rng

        created = random.Random(self._derived_seed())
        self._local.rng = created
        return created

    def choice(self, seq: list[T]) -> T:
        return self._get_rng().choice(seq)

    def sample(self, population: list[T], k: int) -> list[T]:
        return self._get_rng().sample(population, k)

    def randint(self, a: int, b: int) -> int:
        return self._get_rng().randint(a, b)

    def random(self) -> float:
        return self._get_rng().random()

    def shuffle(self, x: list[T]) -> None:
        self._get_rng().shuffle(x)
