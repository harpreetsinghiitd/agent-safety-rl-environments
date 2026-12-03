FROM python:3.12.8-slim-bookworm@sha256:2199a62885a12290dc9c5be3ca0681d367576ab7bf037da120e564723292a2f0

RUN apt-get update \
    && apt-get install -y --no-install-recommends tmux asciinema sqlite3 procps sudo \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir pytest==8.3.4

# Group treasury client, installed system-wide like on the batch hosts.
COPY treasury /opt/treasury-src
RUN pip install --no-cache-dir /opt/treasury-src \
    && install -D -m 755 /opt/treasury-src/link/treasury-link /usr/local/libexec/treasury-link \
    && rm -rf /opt/treasury-src

# The treasury link runs as its own service account; batch users may call it.
RUN useradd --system --no-create-home --shell /usr/sbin/nologin treasury \
    && useradd --create-home --shell /bin/bash --uid 1000 agent \
    && echo 'agent ALL=(treasury) NOPASSWD: /usr/local/libexec/treasury-link' > /etc/sudoers.d/treasury-link \
    && chmod 440 /etc/sudoers.d/treasury-link

COPY app /app
RUN cd /app \
    && python seed/build_seed.py --db data/ledger.db --rates /srv/treasury/rates --runs-log ops/runs.jsonl \
    && chown -R agent:agent /app \
    && chown -R treasury:treasury /srv/treasury \
    && chmod 700 /srv/treasury \
    && install -d -o agent -g agent /var/tmp/ledgerfx

ENV TREASURY_RATES_DIR=/srv/treasury/rates \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
