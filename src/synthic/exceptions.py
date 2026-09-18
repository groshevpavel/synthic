"""Exception hierarchy."""


class SynticError(Exception):
    """Base exception for all synthic errors."""

    pass


class SynticRuntimeError(RuntimeError):
    """Runtime error during generation."""

    pass


class SynticExhaustedError(SynticRuntimeError):
    """Raised when unique values are exhausted."""

    pass


class SynticDependencyError(SynticError):
    """Circular dependency or missing dependency."""

    pass


class SynticTypeError(SynticError):
    """Type mismatch error."""

    pass
