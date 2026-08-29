# Logging setup shared by API, agents and tools.
import logging

from config.settings import settings


def setup_logging() -> None:
    logging.basicConfig(level=settings.mira_log_level, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
