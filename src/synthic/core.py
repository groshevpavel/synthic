"""
Core components, exceptions and markers for synthic.
"""
import random
import threading
from enum import Enum, auto
from typing import Optional


class _NullType:
    """Marker for NULL values in database"""
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self) -> str:
        return "synthic.NULL"

    def __bool__(self) -> bool:
        return False


NULL = _NullType()


class FieldMode(Enum):
    """Field generation modes"""
    DEFAULT = auto()
    FAKER = auto()
    REFRIGERATOR = auto()
    CALLABLE = auto()
    STATIC = auto()
    NULL = auto()
    SELF_REF = auto()
    JSON_BUILDER = auto()
    GEO = auto()


class SynticError(Exception):
    """Base exception"""
    pass


class SynticRuntimeError(RuntimeError):
    """Runtime error"""
    pass


class SynticExhaustedError(SynticRuntimeError):
    """Raised when unique values are exhausted"""
    pass


class SynticDependencyError(SynticError):
    """Circular or invalid dependency"""
    pass


class ThreadSafeRandom:
    """Thread-local random state for concurrent generation"""

    def __init__(self, seed: Optional[int] = None):
        self._seed = seed
        self._local = threading.local()

    def _get_rng(self) -> random.Random:
        if not hasattr(self._local, 'rng'):
            thread_seed = self._seed
            if thread_seed is not None:
                thread_seed += threading.get_ident()
            self._local.rng = random.Random(thread_seed)
        return self._local.rng

    def choice(self, seq):
        return self._get_rng().choice(seq)

    def sample(self, population, k):
        return self._get_rng().sample(population, k)

    def randint(self, a, b):
        return self._get_rng().randint(a, b)

    def random(self):
        return self._get_rng().random()

    def shuffle(self, x):
        return self._get_rng().shuffle(x)


def set_seed(seed: int):
    """Global seed for reproducibility"""
    random.seed(seed)
    from faker import Faker
    Faker.seed(seed)
