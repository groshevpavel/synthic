"""Tests for field decorators and metadata."""

from synthic import NULL, FieldMode, field, self_reference


class TestFieldDecorator:
    def test_field_with_provider(self):
        @field(provider="name")
        def full_name(self) -> str:
            pass

        assert hasattr(full_name, "__synthic_field__")
        meta = full_name.__synthic_field__
        assert meta.provider == "name"
        assert meta.mode == FieldMode.FAKER

    def test_field_with_unique(self):
        @field(provider="email", unique=True)
        def email(self) -> str:
            pass

        meta = email.__synthic_field__
        assert meta.unique is True

    def test_field_applied_to_type_returns_meta(self):
        meta = field(provider="name")(str)
        assert meta.provider == "name"
        assert meta.mode == FieldMode.FAKER
        assert meta.python_type is str

    def test_field_with_depends_on(self):
        @field(depends_on=["first_name", "last_name"])
        def display_name(self) -> str:
            pass

        meta = display_name.__synthic_field__
        assert "first_name" in meta.depends_on
        assert "last_name" in meta.depends_on


class TestSelfReference:
    def test_self_reference_decorator(self):
        @self_reference(null_probability=0.5)
        def parent_id(self) -> int:
            pass

        meta = parent_id.__synthic_field__
        assert meta.mode == FieldMode.SELF_REF
        assert meta.null_probability == 0.5


class TestNullMarker:
    def test_null_singleton(self):
        assert NULL is NULL
        assert not NULL
        assert repr(NULL) == "synthic.NULL"

    def test_null_copy(self):
        import copy

        assert copy.copy(NULL) is NULL
        assert copy.deepcopy(NULL) is NULL
