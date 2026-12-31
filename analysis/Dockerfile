FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.14 /uv /bin/uv
WORKDIR /srv
ENV UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY app ./app
COPY engine ./engine
RUN useradd --system appuser
USER appuser
ENV PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "exec .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port $PORT"]
