"""Entry point: ``python -m orchestrator`` or the ``agent-orchestrator`` script."""

from __future__ import annotations

import logging
import os

import uvicorn

from orchestrator.api.app import create_app
from orchestrator.config import Settings
from orchestrator.container import build_container


def main() -> None:
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    app = create_app(build_container(Settings.from_env()))
    uvicorn.run(
        app,
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        # Open event streams only end with their run; do not wait for that on exit.
        timeout_graceful_shutdown=3,
    )


if __name__ == "__main__":
    main()
