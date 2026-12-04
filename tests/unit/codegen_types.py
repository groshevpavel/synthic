"""Column types the emitter must not treat as plain strings."""

from sqlalchemy import (
    ARRAY,
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    Integer,
    String,
)
from sqlalchemy.orm import declarative_base

_Base = declarative_base()


class Event(_Base):
    __tablename__ = "codegen_events"

    id = Column(Integer, primary_key=True)
    created = Column(DateTime, nullable=False)
    born = Column(Date, nullable=False)
    payload = Column(JSON, nullable=False)
    tags = Column(ARRAY(String), nullable=False)
    phone = Column(String(20), nullable=False)
    note = Column(String(40), nullable=False)
    is_active = Column(Integer, nullable=False)
    is_ready = Column(Boolean, nullable=False)
