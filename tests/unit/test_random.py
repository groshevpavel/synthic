"""Tests for thread-safe random."""

import threading

from synthic.random import ThreadSafeRandom


class TestThreadSafeRandom:
    def test_basic_operations(self):
        rng = ThreadSafeRandom(seed=42)

        assert isinstance(rng.randint(1, 10), int)
        assert 1 <= rng.randint(1, 10) <= 10

        assert isinstance(rng.random(), float)
        assert 0 <= rng.random() < 1

        choice = rng.choice([1, 2, 3])
        assert choice in [1, 2, 3]

        sample = rng.sample([1, 2, 3, 4, 5], 3)
        assert len(sample) == 3
        assert len(set(sample)) == 3

    def test_thread_safety(self):
        rng = ThreadSafeRandom(seed=42)
        results = []

        def generate():
            results.append(rng.randint(0, 1000))

        threads = [threading.Thread(target=generate) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(results) == 10

    def test_reproducibility_with_seed(self):
        rng1 = ThreadSafeRandom(seed=123)
        rng2 = ThreadSafeRandom(seed=123)

        assert rng1.randint(1, 100) == rng2.randint(1, 100)
        assert rng1.random() == rng2.random()

    def test_shuffle(self):
        rng = ThreadSafeRandom(seed=42)
        values = [1, 2, 3, 4, 5]
        rng.shuffle(values)
        assert sorted(values) == [1, 2, 3, 4, 5]
