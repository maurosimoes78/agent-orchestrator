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
        dist = env.get("FRONTEND_DIST")
        origins = env.get("CORS_ORIGINS", "http://localhost:5173")
        return cls(
            architect=ProviderConfig.from_env("ARCHITECT", env),
            worker=ProviderConfig.from_env("WORKER", env),
            worker_concurrency=int(env.get("WORKER_CONCURRENCY", "2")),
            max_attempts=int(env.get("MAX_ATTEMPTS", "2")),
            max_tickets=int(env.get("MAX_TICKETS", "8")),
            request_timeout_seconds=float(env.get("REQUEST_TIMEOUT_SECONDS", "120")),
            frontend_dist=Path(dist) if dist else None,
            cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
        )
