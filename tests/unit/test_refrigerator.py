"""Memory picks stay seeded on the private cursor."""

from synthic.sources.base import RowCursor
from tests.conftest import User


def test_memory_choice_replays_with_seed() -> None:
    def picks(seed: int) -> list[tuple[int, ...]]:
        cursor = RowCursor(columns=[User.id], mode="memory", seed=seed)
        cursor._data = [(1,), (2,), (3,), (4,)]
        return [cursor.get_next() for _ in range(6)]

    assert picks(5) == picks(5)
    assert picks(5) != picks(6)
