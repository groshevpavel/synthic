"""Mapped class whose foreign key points at a table this module does not define."""

from sqlalchemy import Column, ForeignKey, Integer
from sqlalchemy.orm import declarative_base

_Base = declarative_base()


class Invoice(_Base):
    __tablename__ = "codegen_invoices"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("codegen_users.id"), nullable=False)
