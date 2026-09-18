"""Tests for Refrigerator class."""
import pytest
from unittest.mock import Mock
from synthic import Refrigerator
from synthic.exceptions import SynticError, SynticRuntimeError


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
            ref._get_columns()
