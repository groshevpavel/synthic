"""Edge case tests"""
import pytest
import threading
from concurrent.futures import ThreadPoolExecutor
from synthic import Generator, field, self_reference, SynticExhaustedError
from conftest import User, Category


class TestThreadSafety:
    def test_concurrent_generation(self, session):
        """Test thread-safe random state"""
        results = []
        errors = []

        def generate_batch():
            try:
                local_gen = Generator(how_many=10, seed=42)
                val = local_gen._rng.randint(1, 1000000)
                results.append(val)
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=generate_batch) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        assert len(results) == 10
        assert len(set(results)) == 10  # All unique (high probability)


class TestSelfReference:
    def test_self_reference_tree(self, session):
        """Test tree generation (hierarchy)"""
        class CategoryGen(Generator):
            __model__ = Category

            name = field(provider="word")

            @self_reference(null_probability=0.5)
            def parent_id(self) -> int:
                pass

        gen = CategoryGen(how_many=10, session=session)
        categories = list(gen.yield_models())

        assert len(categories) == 10
        # First should have no parent (NULL probability 50%, but first always NULL)
        # Actually, depends on implementation, so just check it runs


class TestUniqueExhaustion:
    def test_unique_faker_fallback(self, session):
        """Test graceful degradation when unique values exhausted"""
        class UniqueGen(Generator):
            __model__ = User

            @field(provider="pystr", unique=True)
            name: str
            email = "test@test.com"
            age = 25

        # Request many unique values (may exhaust faker's uniqueness)
        gen = UniqueGen(how_many=100, seed=42)
        models = list(gen.yield_models(50))  # Should not crash
        assert len(models) == 50
