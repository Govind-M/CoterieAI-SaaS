from alembic import context
from sqlalchemy import create_engine, pool, text

import app.models  # noqa: F401
from app.core.settings import get_settings
from app.database.base import Base, GUEST_SCHEMA


config = context.config
target_metadata = Base.metadata


def include_name(name: str | None, type_: str, _: dict[str, str]) -> bool:
    if type_ == "schema":
        return name == GUEST_SCHEMA
    return True


def run_migrations_offline() -> None:
    settings = get_settings()
    url = settings.migration_database_url or settings.database_url
    context.configure(
        url=url,
        target_metadata=target_metadata,
        include_schemas=True,
        include_name=include_name,
        version_table="guest_alembic_version",
        version_table_schema=GUEST_SCHEMA,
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
        connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {GUEST_SCHEMA}"))
        connection.commit()
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_schemas=True,
            include_name=include_name,
            version_table="guest_alembic_version",
            version_table_schema=GUEST_SCHEMA,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
