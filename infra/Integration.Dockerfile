FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /opt/localloop-context
COPY integration/pyproject.toml ./pyproject.toml
COPY integration/localloop_context ./localloop_context
RUN python -m pip install --no-cache-dir . \
    && groupadd --gid 10001 localloop \
    && useradd --uid 10001 --gid 10001 --home-dir /nonexistent --no-create-home --shell /usr/sbin/nologin localloop
USER 10001:10001
EXPOSE 8780
CMD ["python", "-m", "uvicorn", "localloop_context.main:app", "--host", "0.0.0.0", "--port", "8780", "--workers", "1", "--no-proxy-headers", "--limit-concurrency", "32"]
