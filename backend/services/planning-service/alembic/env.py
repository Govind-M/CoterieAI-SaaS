from alembic import context
from sqlalchemy import create_engine, pool, text

import app.models  # noqa: F401 - imports future models for Alembic metadata
from app.core.settings import get_settings
from app.database.base import Base, PLANNING_SCHEMA


config = context.config

target_metadata = Base.metadata


def include_name(name: str | None, type_: str, parent_names: dict[str, str]) -> bool:
    """Limit autogeneration to objects owned by the planning schema."""

    if type_ == "schema":
        return name == PLANNING_SCHEMA
    return True


def run_migrations_offline() -> None:
    settings = get_settings()
    url = settings.migration_database_url or settings.database_url
    context.configure(
        url=url,
        target_metadata=target_metadata,
        include_schemas=True,
        include_name=include_name,
        version_table="planning_alembic_version",
        version_table_schema=PLANNING_SCHEMA,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    settings = get_settings()
    url = settings.migration_database_url or settings.database_url
    connectable = create_engine(url, poolclass=pool.NullPool)

    with connectable.connect() as connection:
        connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {PLANNING_SCHEMA}"))
        connection.commit()
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_schemas=True,
            include_name=include_name,
            version_table="planning_alembic_version",
            version_table_schema=PLANNING_SCHEMA,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
