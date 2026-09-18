"""Tests for Generator class."""
import pytest
from synthic import Generator, field
from synthic.exceptions import SynticError, SynticDependencyError


class TestGenerator:
    def test_initialization(self):
        gen = Generator(how_many=100, seed=42)
        assert gen._how_many == 100
        assert gen._seed == 42

    def test_context_manager(self):
        with Generator() as gen:
            assert isinstance(gen, Generator)

    def test_sort_fields_detects_circular_dependency(self):
        class BadGen(Generator):
            pass

        gen = BadGen()
        meta = {
            "a": MockMeta(depends_on=("b",)),
            "b": MockMeta(depends_on=("a",)),
        }

        with pytest.raises(SynticDependencyError):
            gen._sort_fields(meta)


class MockMeta:
    def __init__(self, depends_on=()):
        self.depends_on = depends_on
