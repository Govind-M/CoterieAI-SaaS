from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase


PLANNING_SCHEMA = "planning"


class Base(DeclarativeBase):
    """Base class for tables owned by the Planning Service."""

    metadata = MetaData(schema=PLANNING_SCHEMA)
