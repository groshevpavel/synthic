"""COPY text format round-trip for dirty values and batch boundaries."""

from __future__ import annotations

from synthic import Generator, field
from tests.conftest import User

_DIRTY_NAME = "tab\there\nline\rret\\slash юникод"
_DIRTY_EMAIL = "nullish\\N@ex.com"


class _DirtyUserGen(Generator):
    __model__ = User

    @field(provider="name")
    def name(self) -> str:
        pass

    @field(provider="email")
    def email(self) -> str:
        pass

    @field(provider="pyint")
    def age(self) -> int:
        pass

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        self._n = 0

    def generate_model(self) -> User:
        self._n += 1
        return User(name=_DIRTY_NAME, email=f"e{self._n}{_DIRTY_EMAIL}", age=9)


def test_copy_roundtrip_dirty_values(session) -> None:
    result = _DirtyUserGen(how_many=1, seed=1).save(session, strategy="copy", commit=True)
    assert result.rows == 1
    loaded = session.query(User).one()
    assert loaded.name == _DIRTY_NAME
    assert loaded.email == f"e1{_DIRTY_EMAIL}"
    assert loaded.age == 9


def test_copy_batch_boundaries(session) -> None:
    result = _DirtyUserGen(how_many=5, seed=1).save(session, strategy="copy", batch_size=2, commit=True)
    assert result.rows == 5
    assert result.batches == 3
    assert session.query(User).count() == 5
    assert {row.name for row in session.query(User)} == {_DIRTY_NAME}
