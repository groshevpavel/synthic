"""Tests for field decorators and metadata."""

import pytest

from synthic import NULL, Field, FieldMode, field, self_reference
from synthic.exceptions import SynthicConfigError


class TestFieldDecorator:
    def test_field_with_provider(self):
        with pytest.warns(DeprecationWarning, match="deprecated"):

            @field(provider="name")
            def full_name(self) -> str:
                pass

        assert hasattr(full_name, "__synthic_field__")
        meta = full_name.__synthic_field__
        assert meta.provider == "name"
        assert meta.mode == FieldMode.FAKER

    def test_field_with_unique(self):
        with pytest.warns(DeprecationWarning, match="deprecated"):

            @field(provider="email", unique=True)
            def email(self) -> str:
                pass

        meta = email.__synthic_field__
        assert meta.unique is True

    def test_field_applied_to_type_returns_meta(self):
        with pytest.warns(DeprecationWarning, match="deprecated"):
            meta = field(provider="name")(str)
        assert meta.provider == "name"
        assert meta.mode == FieldMode.FAKER
        assert meta.python_type is str

    def test_depends_on_list_is_stored_as_tuple(self):
        marker = Field(provider="name", depends_on=["email"])
        assert marker.depends_on == ("email",)

    def test_field_source_marks_refrigerator(self):
        class Source:
            pass

        with pytest.warns(DeprecationWarning, match="deprecated"):

            @field(source=Source)
            def user_id(self) -> int:
                pass

        assert user_id.__synthic_field__.mode == FieldMode.REFRIGERATOR
        assert user_id.__synthic_field__.source is Source

    def test_field_without_provider_is_rejected(self):
        with pytest.raises(SynthicConfigError, match="derived"):

            @field(depends_on=["first_name", "last_name"])
            def display_name(self) -> str:
                pass


class TestSelfReference:
    def test_self_reference_decorator(self):
        with pytest.warns(DeprecationWarning, match="SelfRef"):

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
