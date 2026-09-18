"""Package import contract used by every other test module."""

import pytest


def test_synthic_package_imports() -> None:
    from synthic import Generator, Refrigerator, field

    assert Generator is not None
    assert Refrigerator is not None
    assert field is not None


def test_legacy_core_module_is_removed() -> None:
    with pytest.raises(ModuleNotFoundError):
        import synthic.core  # noqa: F401
