"""Thread-safe random number generation."""

import random
import threading
from typing import Optional, TypeVar

T = TypeVar("T")


class ThreadSafeRandom:
    """Thread-local random state for concurrent generation."""

    def __init__(self, seed: Optional[int] = None) -> None:
        self._seed = seed
        self._local = threading.local()

    def _get_rng(self) -> random.Random:
        """Get or create thread-local RNG."""
        rng = getattr(self._local, "rng", None)
        if isinstance(rng, random.Random):
            return rng
        thread_seed = self._seed
        if thread_seed is not None:
            thread_seed += threading.get_ident()
        created = random.Random(thread_seed)
        self._local.rng = created
        return created

    def choice(self, seq: list[T]) -> T:
        """Choose random element."""
        return self._get_rng().choice(seq)

    def sample(self, population: list[T], k: int) -> list[T]:
        """Sample k unique elements."""
        return self._get_rng().sample(population, k)

    def randint(self, a: int, b: int) -> int:
        """Random integer in [a, b]."""
        return self._get_rng().randint(a, b)

    def random(self) -> float:
        """Random float in [0, 1)."""
        return self._get_rng().random()

    def shuffle(self, x: list[T]) -> None:
        """Shuffle list in place."""
        self._get_rng().shuffle(x)
