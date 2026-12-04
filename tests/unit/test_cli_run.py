"""run executes generators in foreign-key order and does not commit by default."""

from synthic import GenerationResult, Generator
from synthic.cli.run import run_generators
from tests.unit.cli_run_gens import OrderGen, UserGen


def test_run_saves_parent_before_child_without_commit(monkeypatch) -> None:
    calls: list[tuple[str, int | None, str, bool, int | None]] = []

    def fake_save(self, session, count=None, strategy="orm", **kwargs):
        del session
        calls.append(
            (type(self).__name__, count, strategy, kwargs["commit"], self._seed)
        )
        return GenerationResult(
            rows=count or 0, batches=1, strategy=strategy, elapsed=0.0
        )

    monkeypatch.setattr(Generator, "save", fake_save)
    results = run_generators(
        [OrderGen, UserGen],
        session=object(),
        how_many=4,
        strategy="bulk",
        seed=3,
        commit=False,
    )
    assert [name for name, *_rest in calls] == ["UserGen", "OrderGen"]
    assert calls[0] == ("UserGen", 4, "bulk", False, 3)
    assert calls[1][4] == 4
    assert [result.rows for result in results] == [4, 4]
