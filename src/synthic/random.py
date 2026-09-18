"""Thread-safe random number generation."""
import random
import threading
from typing import List, Optional, TypeVar

T = TypeVar("T")


class ThreadSafeRandom:
    """Thread-local random state for concurrent generation."""

    def __init__(self, seed: Optional[int] = None) -> None:
        self._seed = seed
        self._local = threading.local()

    def _get_rng(self) -> random.Random:
        """Get or create thread-local RNG."""
        if not hasattr(self._local, "rng"):
            thread_seed = self._seed
            if thread_seed is not None:
                thread_seed += threading.get_ident()
            self._local.rng = random.Random(thread_seed)
        return self._local.rng

    def choice(self, seq: List[T]) -> T:
        """Choose random element."""
        return self._get_rng().choice(seq)

    def sample(self, population: List[T], k: int) -> List[T]:
        """Sample k unique elements."""
        return self._get_rng().sample(population, k)

    def randint(self, a: int, b: int) -> int:
        """Random integer in [a, b]."""
        return self._get_rng().randint(a, b)

    def random(self) -> float:
        """Random float in [0, 1)."""
        return self._get_rng().random()

    def shuffle(self, x: List[T]) -> None:
        """Shuffle list in place."""
        self._get_rng().shuffle(x)
