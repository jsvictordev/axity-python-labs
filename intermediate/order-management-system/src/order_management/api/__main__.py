"""Run the OMS API with the configured bind address and logging."""

import logging

import uvicorn

from ..api_settings import APISettings
from .app import create_app


def main() -> None:
    settings = APISettings()
    logging.basicConfig(level=settings.database.log_level)
    uvicorn.run(
        create_app(settings),
        host=settings.app_host,
        port=settings.app_port,
        access_log=False,
    )


if __name__ == "__main__":
    main()
