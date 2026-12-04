"""codegen output runs through the CLI and through async save."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from synthic.cli import main
from synthic.cli.emitter import emit_module
from synthic.cli.run import order_generators
from synthic.generator import Generator
from tests.conftest import Base, Order, User

_MODELS = "tests.conftest"


def _clear(session: Session) -> None:
    for table in reversed(Base.metadata.sorted_tables):
        session.execute(table.delete())
    session.commit()


@pytest.mark.parametrize("strategy", ["orm", "bulk", "copy"])
def test_run_commits_parents_before_children(
    tmp_path, pg_url, engine, strategy: str
) -> None:
    path = tmp_path / "gens.py"
    path.write_text(emit_module(_MODELS))
    main(
        [
            "run",
            str(path),
            "--database-url",
            pg_url,
            "--how-many",
            "3",
            "--strategy",
            strategy,
            "--seed",
            "1",
            "--commit",
        ]
    )
    with Session(engine) as session:
        users = session.query(User).count()
        orders = session.query(Order).count()
        user_ids = {row.id for row in session.query(User)}
        linked = all(
            order.user_id in user_ids for order in session.query(Order)
        )
        _clear(session)
    assert users == 3
    assert orders == 3
    assert linked


def test_run_without_commit_leaves_no_rows(tmp_path, pg_url, engine) -> None:
    path = tmp_path / "gens.py"
    path.write_text(emit_module(_MODELS))
    main(
        [
            "run",
            str(path),
            "--database-url",
            pg_url,
            "--how-many",
            "2",
            "--seed",
            "1",
        ]
    )
    with Session(engine) as session:
        count = session.query(User).count()
    assert count == 0


@pytest.mark.parametrize("strategy", ["orm", "bulk", "copy"])
async def test_codegen_async_save_keeps_foreign_keys(
    async_session, strategy: str
) -> None:
    namespace: dict[str, object] = {}
    exec(emit_module(_MODELS), namespace)
    classes = [
        value
        for value in namespace.values()
        if isinstance(value, type) and issubclass(value, Generator)
    ]
    classes = [cls for cls in classes if cls is not Generator]
    for cls in order_generators(classes):
        result = await cls(how_many=3, seed=1).save(
            async_session, strategy=strategy
        )
        assert result.rows == 3
    user_count = await async_session.scalar(
        select(func.count()).select_from(User)
    )
    order_count = await async_session.scalar(
        select(func.count()).select_from(Order)
    )
    user_ids = set((await async_session.scalars(select(User.id))).all())
    order_ids = set((await async_session.scalars(select(Order.user_id))).all())
    assert user_count == 3
    assert order_count == 3
    assert order_ids <= user_ids
