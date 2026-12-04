"""RandomSource: seeded streams keyed by worker_id, not thread ident."""

from __future__ import annotations

import threading

from synthic.random import RandomSource


class TestRandomSource:
    def test_basic_operations(self) -> None:
        rng = RandomSource(seed=42)

        assert isinstance(rng.randint(1, 10), int)
        assert 1 <= rng.randint(1, 10) <= 10
        assert isinstance(rng.random(), float)
        assert 0 <= rng.random() < 1
        assert rng.choice([1, 2, 3]) in {1, 2, 3}
        sample = rng.sample([1, 2, 3, 4, 5], 3)
        assert len(sample) == 3
        assert len(set(sample)) == 3

    def test_same_seed_and_worker_replay(self) -> None:
        left = RandomSource(seed=123, worker_id=0)
        right = RandomSource(seed=123, worker_id=0)
        assert [left.randint(1, 1000) for _ in range(20)] == [
            right.randint(1, 1000) for _ in range(20)
        ]

    def test_worker_id_changes_stream(self) -> None:
        zero = [
            RandomSource(seed=42, worker_id=0).randint(0, 10**9)
            for _ in range(8)
        ]
        one = [
            RandomSource(seed=42, worker_id=1).randint(0, 10**9)
            for _ in range(8)
        ]
        assert zero != one

    def test_stream_does_not_depend_on_thread_ident(self) -> None:
        expected = RandomSource(seed=42, worker_id=0).randint(0, 10**9)
        results: list[int] = []

        def run() -> None:
            results.append(RandomSource(seed=42, worker_id=0).randint(0, 10**9))

        thread = threading.Thread(target=run)
        thread.start()
        thread.join()
        assert results == [expected]

    def test_shuffle(self) -> None:
        rng = RandomSource(seed=42)
        values = [1, 2, 3, 4, 5]
        rng.shuffle(values)
        assert sorted(values) == [1, 2, 3, 4, 5]

    def test_unseeded_still_draws(self) -> None:
        rng = RandomSource()
        assert isinstance(rng.randint(1, 10), int)
