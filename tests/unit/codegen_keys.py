"""Primary keys the database does not fill. Codegen must emit them."""

from sqlalchemy import Column, Integer, String
from sqlalchemy.orm import declarative_base

_Base = declarative_base()


class Survey(_Base):
    __tablename__ = "codegen_surveys"

    survey_name = Column(String(40), primary_key=True)


class Membership(_Base):
    __tablename__ = "codegen_memberships"

    user_name = Column(String(40), primary_key=True)
    org_id = Column(Integer, primary_key=True)


class Company(_Base):
    __tablename__ = "codegen_key_companies"

    company_id = Column(Integer, primary_key=True)
    title = Column(String(40), nullable=False)


class Alias(_Base):
    __tablename__ = "codegen_aliases"

    alias = Column(String(40), primary_key=True, nullable=True)
