# syntax=docker/dockerfile:1.7
# OCULAR Gateway — production image (ECS/Fargate ready).

ARG PYTHON_VERSION=3.12

# ---- build: resolve and install dependencies into an isolated venv ----------
FROM python:${PYTHON_VERSION}-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
WORKDIR /src
COPY pyproject.toml README.md ./
COPY app ./app
RUN pip install --upgrade pip && pip install .

# ---- runtime ----------------------------------------------------------------
FROM python:${PYTHON_VERSION}-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    OCULAR_ENV=production \
    PORT=8000

RUN groupadd --system --gid 10001 ocular \
 && useradd --system --uid 10001 --gid ocular --no-create-home --shell /usr/sbin/nologin ocular

COPY --from=build /opt/venv /opt/venv
WORKDIR /srv
COPY --chown=root:root app ./app
COPY --chown=root:root migrations ./migrations
COPY --chown=root:root scripts ./scripts
COPY --chown=root:root alembic.ini ./

# Code is root-owned and read-only for the service user; the app keeps no local state.
USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import os,urllib.request,sys; sys.exit(0 if urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8000\")}/health/live', timeout=2).status == 200 else 1)"]

# Exec form: python is PID 1 and receives SIGTERM directly (graceful shutdown).
STOPSIGNAL SIGTERM
CMD ["python", "-m", "app"]
