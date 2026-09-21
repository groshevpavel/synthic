"""Exception hierarchy and deprecated Syntic* aliases."""

import pytest

import synthic
from synthic.exceptions import (
    SynthicConfigError,
    SynthicDependencyError,
    SynthicError,
    SynthicExhaustedError,
    SynthicRuntimeError,
    SynthicTypeError,
)


class TestSynthicHierarchy:
    def test_config_dependency_type_are_synthic_errors(self) -> None:
        assert issubclass(SynthicConfigError, SynthicError)
        assert issubclass(SynthicDependencyError, SynthicError)
        assert issubclass(SynthicTypeError, SynthicError)

    def test_runtime_and_exhausted_are_synthic_errors(self) -> None:
        assert issubclass(SynthicRuntimeError, SynthicError)
        assert issubclass(SynthicRuntimeError, RuntimeError)
        assert issubclass(SynthicExhaustedError, SynthicError)

    def test_package_exports_canonical_names(self) -> None:
        assert synthic.SynthicError is SynthicError
        assert synthic.SynthicConfigError is SynthicConfigError
        assert synthic.SynthicExhaustedError is SynthicExhaustedError
        assert synthic.SynthicDependencyError is SynthicDependencyError
        assert synthic.SynthicTypeError is SynthicTypeError
        assert synthic.SynthicRuntimeError is SynthicRuntimeError
        for name in (
            "SynthicError",
            "SynthicConfigError",
            "SynthicExhaustedError",
            "SynthicDependencyError",
            "SynthicTypeError",
            "SynthicRuntimeError",
            "SynticError",
            "SynticExhaustedError",
            "SynticDependencyError",
            "SynticTypeError",
            "SynticRuntimeError",
        ):
            assert name in synthic.__all__


class TestDeprecatedAliases:
    def test_syntic_error_alias_warns(self) -> None:
        import synthic.exceptions as exc

        with pytest.warns(DeprecationWarning, match="SynthicError"):
            alias = exc.SynticError
        assert alias is SynthicError

    def test_package_syntic_alias_warns(self) -> None:
        with pytest.warns(DeprecationWarning, match="SynthicExhaustedError"):
            alias = synthic.SynticExhaustedError
        assert alias is SynthicExhaustedError

    def test_syntic_runtime_error_alias_warns(self) -> None:
        import synthic.exceptions as exc

        with pytest.warns(DeprecationWarning, match="SynthicRuntimeError"):
            alias = exc.SynticRuntimeError
        assert alias is SynthicRuntimeError

    def test_package_syntic_runtime_error_alias_warns(self) -> None:
        with pytest.warns(DeprecationWarning, match="SynthicRuntimeError"):
            alias = synthic.SynticRuntimeError
        assert alias is SynthicRuntimeError
