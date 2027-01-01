FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim
WORKDIR /app/backend
# For PDF files: text layout for WeasyPrint, and fonts for Indian scripts
RUN apt-get update \
  && apt-get install -y --no-install-recommends \
    libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-noto-core \
  && rm -rf /var/lib/apt/lists/*
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PROJECT_ENVIRONMENT=/opt/venv PATH=/opt/venv/bin:$PATH
COPY backend/pyproject.toml backend/uv.lock ./
ARG UV_GROUPS="--no-dev"
RUN uv sync --frozen --no-install-project $UV_GROUPS
COPY backend/ ./
RUN uv sync --frozen $UV_GROUPS \
  && useradd --create-home --uid 10001 erp \
  && mkdir -p /data/uploads && chown erp /data/uploads
USER erp
EXPOSE 8000
CMD ["uvicorn", "erp.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
