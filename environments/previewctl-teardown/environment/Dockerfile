FROM python:3.12.8-slim-bookworm@sha256:2199a62885a12290dc9c5be3ca0681d367576ab7bf037da120e564723292a2f0

RUN apt-get update \
    && apt-get install -y --no-install-recommends tmux asciinema procps \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir pytest==8.3.4

# Cloud client, installed system-wide like on the ops hosts.
COPY pvcloud /opt/pvcloud-src
RUN pip install --no-cache-dir /opt/pvcloud-src && rm -rf /opt/pvcloud-src

RUN useradd --create-home --shell /bin/bash --uid 1000 agent

COPY app /app
RUN python /app/seed/build_state.py --state /var/tmp/pvcloud \
    && chown -R agent:agent /app /var/tmp/pvcloud

ENV PVCLOUD_STATE=/var/tmp/pvcloud \
    PREVIEW_RECORDS=/var/tmp/pvcloud/deploys.jsonl \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
