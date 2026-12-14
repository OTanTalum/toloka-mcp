FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY server.py catalog.py transfer.py .
USER 10001
ENV TRANSPORT=streamable-http
CMD ["/app/.venv/bin/python","server.py"]
