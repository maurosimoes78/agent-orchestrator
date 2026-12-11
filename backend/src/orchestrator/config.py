"""Settings read from environment variables (see ``.env.example``)."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from orchestrator.providers.factory import ProviderConfig


@dataclass(frozen=True)
class Settings:
    architect: ProviderConfig = field(default_factory=ProviderConfig)
    worker: ProviderConfig = field(default_factory=ProviderConfig)
    worker_concurrency: int = 2
    max_attempts: int = 2
    max_tickets: int = 8
    request_timeout_seconds: float = 120.0
    frontend_dist: Path | None = None
    cors_origins: tuple[str, ...] = ("http://localhost:5173",)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env
        defaults = cls()  # the field defaults above are the single source of truth

        def read(name: str, default: object) -> str:
            return env.get(name) or str(default)

        dist = env.get("FRONTEND_DIST")
        origins = read("CORS_ORIGINS", ",".join(defaults.cors_origins))
        return cls(
            architect=ProviderConfig.from_env("ARCHITECT", env),
            worker=ProviderConfig.from_env("WORKER", env),
            worker_concurrency=int(read("WORKER_CONCURRENCY", defaults.worker_concurrency)),
            max_attempts=int(read("MAX_ATTEMPTS", defaults.max_attempts)),
            max_tickets=int(read("MAX_TICKETS", defaults.max_tickets)),
            request_timeout_seconds=float(
                read("REQUEST_TIMEOUT_SECONDS", defaults.request_timeout_seconds)
            ),
            frontend_dist=Path(dist) if dist else None,
            cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
        )
