# Servidor online: API + dashboard web + app mobile (PWA) do fantasy
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    BASKETBALL_WEB_DB=/data/basketball_web.db \
    FANTASY_ROUND_MINUTES=1440
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir ".[server]" && useradd -m app && mkdir -p /data && chown app /data
USER app
VOLUME ["/data"]
EXPOSE 8000
CMD ["sh", "-c", "uvicorn src.web.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
