"""Parent mapped in its own module. The child module imports this class."""

from sqlalchemy import Column, Integer, String
from sqlalchemy.orm import declarative_base

_Base = declarative_base()


class Company(_Base):
    __tablename__ = "codegen_fk_companies"

    id = Column(Integer, primary_key=True)
    name = Column(String(40), nullable=False)
