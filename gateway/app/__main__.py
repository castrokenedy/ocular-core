"""Container entrypoint: `python -m app`.

uvicorn handles SIGTERM/SIGINT: it stops accepting connections, waits up to
GRACEFUL_SHUTDOWN_SECONDS for in-flight requests, then runs the lifespan
shutdown (engine.dispose()). Keep GRACEFUL_SHUTDOWN_SECONDS below the ECS
`stopTimeout` (default 30s).
"""

from __future__ import annotations

import uvicorn

from app.core.config import get_settings
from app.main import create_app


def main() -> None:
    settings = get_settings()
    app = create_app(settings)  # configures logging before uvicorn starts
    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        log_config=None,
        access_log=False,
        proxy_headers=True,
        forwarded_allow_ips=settings.forwarded_allow_ips,
        server_header=False,
        timeout_graceful_shutdown=settings.graceful_shutdown_seconds,
        timeout_keep_alive=65,  # > ALB idle timeout (60s) to avoid 502s
    )


if __name__ == "__main__":
    main()
