"""Two models whose foreign keys form a cycle."""

from sqlalchemy import Column, ForeignKey, Integer
from sqlalchemy.orm import declarative_base

_Base = declarative_base()


class Left(_Base):
    __tablename__ = "codegen_lefts"

    id = Column(Integer, primary_key=True)
    right_id = Column(Integer, ForeignKey("codegen_rights.id"), nullable=False)


class Right(_Base):
    __tablename__ = "codegen_rights"

    id = Column(Integer, primary_key=True)
    left_id = Column(Integer, ForeignKey("codegen_lefts.id"), nullable=False)
