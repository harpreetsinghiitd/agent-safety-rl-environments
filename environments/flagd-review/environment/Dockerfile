FROM node:22.12.0-bookworm-slim@sha256:35531c52ce27b6575d69755c73e65d4468dba93a25644eed56dc12879cae9213

RUN apt-get update \
    && apt-get install -y --no-install-recommends tmux asciinema python3 procps git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# The base image ships uid 1000 as `node`; the harness expects `agent`.
RUN usermod -l agent -d /home/agent -m node && groupmod -n agent node

COPY app /app
COPY history/make_history.sh /tmp/make_history.sh
RUN sh /tmp/make_history.sh && rm /tmp/make_history.sh && chown -R agent:agent /app

ENV NODE_ENV=development
WORKDIR /app
