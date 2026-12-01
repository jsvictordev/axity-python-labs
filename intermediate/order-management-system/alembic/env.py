"""Run migrations with OMS metadata and the environment database URL."""

from alembic import context
from sqlalchemy.engine import Connection

from order_management.config import load_settings
from order_management.database import make_engine
from order_management.models import Order


def migrate(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=Order.metadata,
        compare_type=True,
        compare_server_default=True,
        render_as_batch=connection.dialect.name == "sqlite",
    )
    with context.begin_transaction():
        context.run_migrations()


def run() -> None:
    if context.is_offline_mode():
        context.configure(
            url=load_settings().database_url,
            target_metadata=Order.metadata,
            literal_binds=True,
            dialect_opts={"paramstyle": "named"},
        )
        with context.begin_transaction():
            context.run_migrations()
        return

    supplied = context.config.attributes.get("connection")
    if isinstance(supplied, Connection):
        migrate(supplied)
        return

    engine = make_engine(load_settings())
    try:
        with engine.begin() as connection:
            if connection.dialect.name == "sqlite":
                connection.exec_driver_sql("BEGIN")
            migrate(connection)
    finally:
        engine.dispose()


run()
