"""Refrigerator integration tests against real PostgreSQL."""

import pytest

from synthic import Refrigerator
from synthic.exceptions import SynthicError, SynthicExhaustedError
from tests.conftest import User


class UserRef(Refrigerator):
    id: User.id
    name: User.name
    email: User.email


class TestRefrigeratorMemory:
    def test_basic_load(self, session, sample_users):
        ref = UserRef(how_many=10, session=session, mode="memory")
        ref.load()
        assert len(ref._data) == 3
        assert ref.get_value("name") in {"Alice", "Bob", "Charlie"}

    def test_unique_only(self, session, sample_users):
        ref = UserRef(how_many=10, session=session, mode="memory")
        ref.unique_only().load()

        names = set()
        for _ in range(3):
            ref.get_next()
            names.add(ref.get_value("name"))

        assert names == {"Alice", "Bob", "Charlie"}

        with pytest.raises(SynthicExhaustedError):
            ref.get_next()

    def test_random_seed_consistency(self, session, sample_users):
        ref1 = UserRef(how_many=10, session=session, mode="memory", seed=123)
        ref1.load()
        first = ref1.get_value("name")

        ref2 = UserRef(how_many=10, session=session, mode="memory", seed=123)
        ref2.load()
        second = ref2.get_value("name")

        assert first == second

    def test_invalid_column(self, session, sample_users):
        ref = UserRef(how_many=10, session=session, mode="memory")
        ref.load()

        with pytest.raises(SynthicError):
            ref.get_value("nonexistent")


class TestRefrigeratorStreaming:
    def test_streaming_basic(self, session, sample_users):
        ref = UserRef(how_many=2, session=session, mode="streaming", batch_size=1, key_column="id")
        ref.load()

        rows = [ref.get_next() for _ in range(2)]
        assert len(rows) == 2

    def test_streaming_exhaustion(self, session, sample_users):
        ref = UserRef(how_many=10, session=session, mode="streaming", key_column="id")
        ref.load()

        for _ in range(3):
            ref.get_next()

        with pytest.raises(SynthicExhaustedError):
            ref.get_next()
