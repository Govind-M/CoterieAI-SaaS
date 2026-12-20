from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

WEDDING_SCHEMA = "wedding"
ACTIVITY_SCHEMA = "activity"


class Base(DeclarativeBase):
    metadata = MetaData(schema=WEDDING_SCHEMA)