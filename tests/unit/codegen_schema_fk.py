"""Schema tables whose foreign key strings omit the schema name."""

from typing import Any, ClassVar

from sqlalchemy import Column, ForeignKey, Integer, String
from sqlalchemy.orm import declarative_base

_Base = declarative_base()


class Survey(_Base):
    __tablename__ = "codegen_schema_surveys"
    __table_args__: ClassVar[dict[str, Any]] = {"schema": "dm"}

    survey_name = Column(String(64), primary_key=True)


class Sample(_Base):
    __tablename__ = "codegen_schema_samples"
    __table_args__: ClassVar[dict[str, Any]] = {"schema": "dm"}

    id = Column(Integer, primary_key=True)
    survey_name = Column(
        String(64),
        ForeignKey("codegen_schema_surveys.survey_name"),
        nullable=False,
    )


class Orphan(_Base):
    __tablename__ = "codegen_schema_orphans"
    __table_args__: ClassVar[dict[str, Any]] = {"schema": "dm"}

    id = Column(Integer, primary_key=True)
    ghost_id = Column(
        Integer,
        ForeignKey("codegen_schema_ghosts.id"),
        nullable=False,
    )
