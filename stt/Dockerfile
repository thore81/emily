FROM python:3.13.18-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HUB_DISABLE_TELEMETRY=1 HOME=/tmp

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-deps -r requirements.txt && useradd --system --uid 10001 --home /srv emily && mkdir -p /models/whisper /models/piper && chown -R emily /models
COPY server.py .
USER emily
EXPOSE 9000
HEALTHCHECK --interval=30s --timeout=3s --start-period=600s --retries=3 \
  CMD python -c "import urllib.request,json,sys; sys.exit(0 if json.load(urllib.request.urlopen('http://127.0.0.1:9000/healthz', timeout=2))['ok'] else 1)"
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "9000", "--no-server-header", "--no-access-log"]
