"""Tests for Refrigerator class."""

from collections import deque
from unittest.mock import Mock

import pytest

from synthic import Refrigerator
from synthic.exceptions import SynticError, SynticExhaustedError, SynticRuntimeError
from tests.conftest import User


class TestRefrigerator:
    def test_initialization(self):
        ref = Refrigerator(how_many=100, mode="memory")
        assert ref._how_many == 100
        assert ref._mode == "memory"

    def test_unique_only_chain(self):
        ref = Refrigerator(how_many=10).unique_only()
        assert ref._unique_only is True

    def test_with_session(self):
        mock_session = Mock()
        ref = Refrigerator().with_session(mock_session)
        assert ref._session is mock_session

    def test_load_memory_without_session_raises(self):
        ref = Refrigerator(mode="memory")
        with pytest.raises(SynticRuntimeError):
            ref.load()

    def test_get_columns_empty_raises(self):
        ref = Refrigerator()
        with pytest.raises(SynticError):
            ref._build_base_query()

    def test_load_streaming_without_session_raises(self):
        ref = Refrigerator(mode="streaming")
        with pytest.raises(SynticRuntimeError):
            ref.load()

    def test_resolve_column_from_model_class(self):
        class UserRef(Refrigerator):
            name: User

        columns = UserRef()._get_columns()
        assert len(columns) == 1
        assert columns[0].key == "name"

    def test_custom_query_hook(self):
        class UserRef(Refrigerator):
            id: User.id

            def __query__(self, query):
                return query.limit(1)

        query = UserRef()._build_base_query()
        assert query is not None

    def test_getattr_reads_current_row(self):
        ref = Refrigerator()
        ref._current = (11,)
        ref._col_indexes = {"id": 0}
        assert ref.id == 11
        with pytest.raises(AttributeError):
            _ = ref._private

    def test_get_next_memory_requires_data(self):
        ref = Refrigerator(mode="memory")
        with pytest.raises(SynticRuntimeError):
            ref.get_next()

    def test_unique_streaming_deduplicates_and_exhausts(self):
        ref = Refrigerator(mode="streaming", key_column="id", how_many=10)
        ref._col_indexes = {"id": 0}
        ref._buffer = deque([(1,), (1,), (2,)])
        ref._exhausted = True
        ref.unique_only()

        assert ref.get_next() == (1,)
        assert ref.get_next() == (2,)
        with pytest.raises(SynticExhaustedError):
            ref.get_next()

    def test_fetch_streaming_batch_noop_when_exhausted(self):
        ref = Refrigerator(mode="streaming", key_column="id")
        ref._exhausted = True
        assert ref._fetch_streaming_batch() is False
