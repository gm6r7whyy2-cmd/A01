FROM ghcr.io/astral-sh/uv:0.13.6 AS uv
FROM python:3.11-slim-bookworm
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY --chmod=0444 server.py instagram_schedule.py ./
RUN install -d -o 65534 -g 65534 -m 0700 /var/lib/a01
USER 65534:65534
CMD ["/app/.venv/bin/python", "-B", "server.py"]
