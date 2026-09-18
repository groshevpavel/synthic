"""Edge-case generation without a live database."""

import threading

from synthic import Generator, field, self_reference
from tests.conftest import Category, User


class TestThreadSafety:
    def test_concurrent_generation(self) -> None:
        results: list[int] = []
        errors: list[BaseException] = []

        def generate_batch() -> None:
            try:
                local_gen = Generator(how_many=10, seed=42)
                results.append(local_gen._rng.randint(1, 1_000_000))
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=generate_batch) for _ in range(10)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert errors == []
        assert len(results) == 10


class TestSelfReference:
    def test_self_reference_tree(self) -> None:
        class CategoryGen(Generator):
            __model__ = Category

            @field(provider="word")
            def name(self) -> str:
                pass

            @self_reference(null_probability=0.5)
            def parent_id(self) -> int:
                pass

        categories = list(CategoryGen(how_many=10, seed=42).yield_models())
        assert len(categories) == 10
        assert all(isinstance(category.name, str) and category.name for category in categories)


class TestUniqueFaker:
    def test_unique_faker_does_not_crash(self) -> None:
        class UniqueGen(Generator):
            __model__ = User

            @field(provider="pystr", unique=True)
            def name(self) -> str:
                pass

            @field(provider="email")
            def email(self) -> str:
                pass

        models = list(UniqueGen(how_many=100, seed=42).yield_models(50))
        assert len(models) == 50
