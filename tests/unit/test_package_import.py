"""Package import contract used by every other test module."""

from importlib.resources import files

import pytest


def test_synthic_package_imports() -> None:
    import synthic
    from synthic import GenerationResult, Generator, field

    assert Generator is not None
    assert GenerationResult is not None
    assert field is not None
    for removed in ("Refrigerator", "AsyncGenerator"):
        with pytest.raises(AttributeError):
            getattr(synthic, removed)


def test_legacy_core_module_is_removed() -> None:
    with pytest.raises(ModuleNotFoundError):
        import synthic.core  # noqa: F401


def test_legacy_types_module_is_removed() -> None:
    with pytest.raises(ModuleNotFoundError):
        import synthic.types  # noqa: F401


def test_py_typed_marker_is_packaged() -> None:
    assert (files("synthic") / "py.typed").is_file()
