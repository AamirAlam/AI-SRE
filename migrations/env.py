import os

from alembic import context
from sqlalchemy import create_engine, pool

from ai_sre.storage import metadata, normalize_database_url

database_url = normalize_database_url(os.environ["DATABASE_URL"])

if context.is_offline_mode():
    context.configure(url=database_url, target_metadata=metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(database_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=metadata)
        with context.begin_transaction():
            context.run_migrations()
