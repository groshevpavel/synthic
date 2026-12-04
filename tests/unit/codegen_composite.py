"""Composite foreign key. Codegen must refuse it."""

from sqlalchemy import Column, ForeignKeyConstraint, Integer, String
from sqlalchemy.orm import declarative_base

_Base = declarative_base()


class Widget(_Base):
    __tablename__ = "codegen_widgets"

    id = Column(Integer, primary_key=True)
    left = Column(Integer, nullable=False)
    right = Column(String(20), nullable=False)
    __table_args__ = (
        ForeignKeyConstraint(
            ["left", "right"], ["codegen_users.id", "codegen_users.email"]
        ),
    )
