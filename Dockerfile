FROM ghcr.io/astral-sh/uv:0.10.0 AS uv_bin
FROM python:3.12-slim
COPY --from=uv_bin /uv /uvx /usr/local/bin/
WORKDIR /app
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH"
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev
COPY . .
# En pasos posteriores Compose fijará el comando de runner/dashboard.
CMD ["python", "--version"]
