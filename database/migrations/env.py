"""Alembic ortam betiği — async SQLAlchemy engine ile çalışacak şekilde
yapılandırılmıştır (bkz. Belge 08, madde 6).

Veritabanı bağlantı adresi ``alembic.ini`` içinde sabit yazılmaz; her zaman
``bist_shared.config.get_settings()`` üzerinden ortam değişkenlerinden
okunur. Bu sayede dev/staging/prod ortamları arasında geçiş yaparken
``alembic.ini`` dosyasının değiştirilmesi gerekmez.
"""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from bist_database.base import Base

# Domain modelleri Base.metadata'ya kaydolmaları için burada import edilir;
# `alembic revision --autogenerate` bu modelleri görebilir (Faz 3).
from bist_database.models import instruments as _instruments  # noqa: F401
from bist_database.models import price_history as _price_history  # noqa: F401
from bist_shared.config import get_settings

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_url() -> str:
    """Veritabanı bağlantı adresini merkezi ayarlardan okur."""
    return get_settings().database_url


def run_migrations_offline() -> None:
    """``--sql`` (offline) modunda migration SQL'i üretir."""
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Gerçek bir veritabanı bağlantısı üzerinden (async) migration uygular."""
    configuration = config.get_section(config.config_ini_section) or {}
    configuration["sqlalchemy.url"] = get_url()

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
