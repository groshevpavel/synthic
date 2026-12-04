"""UUID columns the emitter must map to the uuid4 provider."""

from sqlalchemy import Column, Integer, String, Uuid
from sqlalchemy.orm import declarative_base

_Base = declarative_base()


class Ticket(_Base):
    __tablename__ = "codegen_uuid_tickets"

    id = Column(Integer, primary_key=True)
    trace = Column(Uuid, nullable=False)
    label = Column(String(40), nullable=False)
