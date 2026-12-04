"""Child whose foreign key points at a class defined in another module."""

from sqlalchemy import Column, ForeignKey, Integer, String

from tests.unit.codegen_fk_parent import _Base


class Phone(_Base):
    __tablename__ = "codegen_fk_phones"

    phone_number = Column(String(20), primary_key=True)
    company_id = Column(
        Integer, ForeignKey("codegen_fk_companies.id"), nullable=False
    )
