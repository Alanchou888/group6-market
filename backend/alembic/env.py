from alembic import context

from app.core.config import database_url
from app.db.models import Base
from app.db.session import make_engine


def run_migrations() -> None:
    common = {
        "target_metadata": Base.metadata,
        "compare_type": True,
        "compare_server_default": True,
    }
    if context.is_offline_mode():
        context.configure(url=database_url(), literal_binds=True, **common)
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = make_engine()
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, **common)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run_migrations()
