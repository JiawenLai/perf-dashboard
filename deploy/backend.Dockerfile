ARG PYTHON_IMAGE=python:3.13-slim
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.6

FROM ${UV_IMAGE} AS uv_bin

FROM ${PYTHON_IMAGE}

COPY --from=uv_bin /uv /uvx /bin/

ARG UV_INDEX_URL=""
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:${PATH}"

WORKDIR /app

# 仅先复制依赖声明以充分利用构建缓存
COPY backend/pyproject.toml backend/uv.lock ./
RUN if [ -n "${UV_INDEX_URL}" ]; then \
      uv sync --frozen --no-dev --no-install-project --default-index "${UV_INDEX_URL}"; \
    else \
      uv sync --frozen --no-dev --no-install-project; \
    fi

COPY backend/app ./app

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=3)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
