FROM python:3.13.18-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-deps -r requirements.txt \
 && useradd --system --uid 10001 --home /app emily \
 && mkdir -p /data && chown emily /data

COPY emily ./emily
COPY prompt ./prompt
COPY static ./static
# Version shown in the parents' area: commit, branch, tag and date from the .git build context.
RUN --mount=type=bind,from=git,target=/git python -m emily.version /git /app/version.json

USER emily
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
CMD ["uvicorn", "emily.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--no-server-header"]
