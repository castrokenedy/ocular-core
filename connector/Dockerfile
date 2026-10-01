# syntax=docker/dockerfile:1.7
# OCULAR Connector — on-premises image (clinic LAN).

ARG PYTHON_VERSION=3.12

FROM python:${PYTHON_VERSION}-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
WORKDIR /src
COPY pyproject.toml README.md ./
COPY ocular_connector ./ocular_connector
RUN pip install --upgrade pip && pip install .

FROM python:${PYTHON_VERSION}-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    OCULAR_ENV=production \
    CONNECTOR_DATA_DIR=/var/lib/ocular-connector \
    CONNECTOR_HEALTH_HOST=0.0.0.0

RUN groupadd --system --gid 10001 ocular \
 && useradd --system --uid 10001 --gid ocular --no-create-home --shell /usr/sbin/nologin ocular \
 && mkdir -p /var/lib/ocular-connector \
 && chown 10001:10001 /var/lib/ocular-connector \
 && chmod 0700 /var/lib/ocular-connector

COPY --from=build /opt/venv /opt/venv
WORKDIR /srv
COPY --chown=root:root ocular_connector ./ocular_connector

USER 10001:10001
# The spool (originals + SQLite state) MUST live on a persistent volume.
VOLUME ["/var/lib/ocular-connector"]
EXPOSE 11112 8081

HEALTHCHECK --interval=15s --timeout=3s --start-period=15s --retries=3 \
  CMD ["python", "-c", "import os,urllib.request,sys; sys.exit(0 if urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"CONNECTOR_HEALTH_PORT\",\"8081\")}/health/live', timeout=2).status == 200 else 1)"]

STOPSIGNAL SIGTERM
CMD ["python", "-m", "ocular_connector", "run"]
