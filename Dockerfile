FROM python:3.12-slim-bookworm

# Variáveis de ambiente para execução limpa do Python com verificação estrita de TLS
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DEBIAN_FRONTEND=noninteractive \
    TZ=America/Campo_Grande \
    PIP_DEFAULT_TIMEOUT=120 \
    REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt

WORKDIR /app

# Instala dependências do sistema e certificados confiáveis
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    build-essential \
    tzdata \
    tesseract-ocr \
    tesseract-ocr-por \
    && update-ca-certificates \
    && ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Se existirem certificados corporativos/CA adicionais em certs/, instala na store oficial do SO
COPY certs* /tmp/certs/
RUN if [ -d /tmp/certs ] && [ -n "$(ls -A /tmp/certs 2>/dev/null)" ]; then \
        cp /tmp/certs/*.crt /usr/local/share/ca-certificates/ 2>/dev/null || true; \
        update-ca-certificates; \
    fi && rm -rf /tmp/certs

# Instala uv (gerenciador de pacotes Python em Rust)
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Copia e instala dependências do Python com uv (reprodutível via uv.lock, sem cache residual na imagem)
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_CACHE=1 \
    UV_NATIVE_TLS=true \
    PATH="/app/.venv/bin:$PATH"
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Cria usuário não-privilegiado para execução segura do contêiner (Princípio do Menor Privilégio)
RUN groupadd --gid 10001 appgroup \
    && useradd --uid 10001 --gid 10001 --shell /usr/sbin/nologin --create-home appuser

# Copia a aplicação e baixa bibliotecas frontend 100% offline em web/vendor/ (Zero CDN)
COPY --chown=appuser:appgroup . .
RUN python scripts/download_libs.py \
    && mkdir -p /app/data /app/logs \
    && chown -R appuser:appgroup /app/web/vendor /app/data /app/logs \
    && chmod 750 /app/data /app/logs

USER appuser

ARG PORT=8502
ENV PORT=${PORT}

# Expõe a porta HTTP do servidor FastAPI + PWA Offline
EXPOSE ${PORT}

# Healthcheck nativo da API FastAPI
HEALTHCHECK --interval=10s --timeout=5s --start-period=15s --retries=3 \
    CMD curl --fail http://127.0.0.1:${PORT}/api/health || exit 1

ARG APP_VERSION=2.1.0
LABEL org.opencontainers.image.version="${APP_VERSION}"

CMD ["sh", "-c", "exec uvicorn src.api.main:app --host 0.0.0.0 --port ${PORT:-8502}"]
