from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool, text

from app import models
from app.core.settings import get_settings
from app.database import Base
from app.database.base import ACTIVITY_SCHEMA, WEDDING_SCHEMA

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_settings()
target_metadata = Base.metadata

SERVICE_SCHEMAS = {WEDDING_SCHEMA, ACTIVITY_SCHEMA}


def include_name(name, type_, parent_names):
    if type_ == "schema":
        return name in SERVICE_SCHEMAS

    if type_ == "table":
        return parent_names.get("schema_name") in SERVICE_SCHEMAS

    return True


def include_object(object_, name, type_, reflected, compare_to):
    if type_ == "table":
        table_schema = object_.schema or object_.metadata.schema
        return table_schema in SERVICE_SCHEMAS

    return True


def run_migrations_offline() -> None:
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        include_schemas=True,
        include_name=include_name,
        include_object=include_object,
        version_table="wedding_alembic_version",
        version_table_schema=WEDDING_SCHEMA,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = create_engine(
        settings.database_url,
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        connection.execute(text("CREATE SCHEMA IF NOT EXISTS wedding"))
        connection.execute(text("CREATE SCHEMA IF NOT EXISTS activity"))
        connection.commit()

        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_schemas=True,
            include_name=include_name,
            include_object=include_object,
            version_table="wedding_alembic_version",
            version_table_schema=WEDDING_SCHEMA,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()