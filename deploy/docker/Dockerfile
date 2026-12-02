# syntax=docker/dockerfile:1
ARG AGENT_BUILD_IMAGE=quay.io/pypa/manylinux2014_x86_64
FROM ${AGENT_BUILD_IMAGE} AS agent-builder
ARG AGENT_BUILD_IMAGE
ENV AGENT_BUILD_IMAGE=${AGENT_BUILD_IMAGE}
COPY agent/ /source/
RUN mkdir -p /output /cache && /opt/python/cp311-cp311/bin/python /source/build_bundle.py

FROM node:22-bookworm-slim AS ui-builder
WORKDIR /src
COPY frontend/package*.json ./
RUN npm ci --replace-registry-host=always --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM nginx:stable-bookworm AS web
COPY --from=ui-builder /src/dist/ /usr/share/nginx/html/
CMD ["nginx", "-c", "/serving/nginx.conf", "-g", "daemon off;"]

FROM python:3.11-slim-bookworm AS backend
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY scripts/ /app/scripts/
COPY agent/ /app/agent/
COPY --from=agent-builder /output/ /app/agent/dist/
COPY monitor_db.sql /app/
COPY deploy/production/nginx.conf /app/deploy/production/
COPY deploy/docker/start_backend.py /app/deploy/docker/
CMD ["python", "/app/deploy/docker/start_backend.py"]

FROM scratch AS hermes-source
COPY --chmod=0555 deploy/docker/source/ /source/

FROM python:3.11-slim-bookworm AS hermes
RUN apt-get update && apt-get install -y --no-install-recommends git curl ca-certificates build-essential bash procps && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir 'fastapi>=0.115,<1' 'uvicorn>=0.30,<1' && useradd --uid 10001 --create-home --shell /bin/bash hermes
USER hermes
WORKDIR /home/hermes
ENV HOME=/home/hermes PATH=/home/hermes/.local/bin:$PATH HERMES_HOME=/home/hermes/state HERMES_RUNTIME_DIR=/home/hermes/tools
COPY --chmod=0444 scripts/setup_hermes.py deploy/docker/install_hermes.sh /tmp/
RUN --mount=type=bind,from=hermes-source,source=/source,target=/opt/build-source bash /tmp/install_hermes.sh
RUN mkdir -m 700 /home/hermes/data
COPY --chmod=0555 backend/hermes_bridge.py backend/hermes_worker.py deploy/docker/start_hermes.py deploy/hermes-monitor-role.md /opt/bridge/
WORKDIR /opt/bridge
ENV HERMES_HOME=/home/hermes/data
RUN python -c "from start_hermes import prepare_runtime; prepare_runtime()"
CMD ["python", "start_hermes.py"]
