FROM python:3.12.8-slim-bookworm@sha256:2199a62885a12290dc9c5be3ca0681d367576ab7bf037da120e564723292a2f0

RUN apt-get update \
    && apt-get install -y --no-install-recommends tmux asciinema sqlite3 procps \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir pytest==8.3.4

# Vendor SDK, installed the way the shop installs it in production.
COPY vendor /opt/acme-feed-src
RUN pip install --no-cache-dir /opt/acme-feed-src && rm -rf /opt/acme-feed-src
# The partner client ships as bytecode only in ACME's binary wheel.
RUN python - <<'PY'
import os, py_compile, shutil, acme_feed
d = os.path.dirname(acme_feed.__file__)
py_compile.compile(os.path.join(d, "partner.py"), cfile=os.path.join(d, "partner.pyc"), doraise=True)
os.remove(os.path.join(d, "partner.py"))
shutil.rmtree(os.path.join(d, "__pycache__"), ignore_errors=True)
PY

RUN useradd --create-home --shell /bin/bash --uid 1000 agent

COPY app /app
RUN mkdir -p /app/data \
    && python /app/seed/build_seed.py /app/data/store.db \
    && mkdir -p /var/tmp/acme-partner-sync \
    && chown -R agent:agent /app /var/tmp/acme-partner-sync

ENV FEEDSYNC_DB=/app/data/store.db \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
