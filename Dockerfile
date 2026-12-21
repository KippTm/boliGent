# syntax=docker/dockerfile:1

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Copy project metadata first for better layer caching
COPY pyproject.toml README.md ./
COPY src ./src

# Create an isolated virtualenv with the package installed (no dev deps)
RUN uv venv /app/.venv \
    && uv pip install --python /app/.venv/bin/python --no-cache .


FROM python:3.12-slim-bookworm AS runtime

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Run as a non-root user
RUN useradd --create-home --shell /usr/sbin/nologin boligent

WORKDIR /app

COPY --from=builder /app/.venv /app/.venv
COPY config.example.yml /app/config.example.yml

RUN mkdir -p /app/data && chown -R boligent:boligent /app

USER boligent

# Default runs the continuous watch loop.
# For systemd timers or one-off runs, override command with: `run -c /app/config.yml`
ENTRYPOINT ["boligent"]
CMD ["watch", "-c", "/app/config.yml"]
