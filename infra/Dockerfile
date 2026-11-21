# Python slim has arm64 builds for common Armbian STB hardware.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /opt/localloop
COPY backend/pyproject.toml /opt/localloop/pyproject.toml
COPY backend/app /opt/localloop/app
RUN python -m pip install --no-cache-dir . \
    && groupadd --gid 10001 localloop \
    && useradd --uid 10001 --gid 10001 --home-dir /nonexistent --no-create-home --shell /usr/sbin/nologin localloop \
    && mkdir -p /var/lib/localloop \
    && chown 10001:10001 /var/lib/localloop

USER 10001:10001
EXPOSE 8765
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8765", "--workers", "1", "--no-proxy-headers"]
