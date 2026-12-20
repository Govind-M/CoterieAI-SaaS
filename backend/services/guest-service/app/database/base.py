from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase


GUEST_SCHEMA = "guest"


class Base(DeclarativeBase):
    metadata = MetaData(schema=GUEST_SCHEMA)
