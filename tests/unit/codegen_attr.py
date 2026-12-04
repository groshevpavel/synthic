"""Primary key attribute name differs from the column name."""

from sqlalchemy import Column, ForeignKey, Integer
from sqlalchemy.orm import declarative_base

_Base = declarative_base()


class Account(_Base):
    __tablename__ = "codegen_accounts"

    id = Column("account_id", Integer, primary_key=True)


class Ledger(_Base):
    __tablename__ = "codegen_ledgers"

    id = Column(Integer, primary_key=True)
    account_id = Column(
        Integer, ForeignKey("codegen_accounts.account_id"), nullable=False
    )
