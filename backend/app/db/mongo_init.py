"""Run with `python -m app.db.mongo_init`: the MongoDB counterpart of `alembic upgrade head`."""

import asyncio
import logging

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.mongo import create_mongo_client, ensure_collections

logger = logging.getLogger(__name__)


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    client = create_mongo_client(settings)
    try:
        created = await ensure_collections(
            client[settings.mongo_db], settings.metrics_retention_days
        )
        logger.info("mongo collections ready (created: %s)", ", ".join(created) or "none")
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
