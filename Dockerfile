FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY proofline ./proofline
RUN uv sync --frozen --no-dev
ENV DB_PATH=/data/proofline.db PYTHONUNBUFFERED=1
VOLUME /data
CMD ["uv", "run", "--no-dev", "python", "-m", "proofline"]
