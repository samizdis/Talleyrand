# Production image for the backend: a plain uvicorn process serving
# talleyrand.main:app on :8000. Used by docker-compose.selfhost.yml; the dev
# compose uses dev.Dockerfile (bind-mounted source, auto-reload) instead.
FROM python:3.13.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PDM_CHECK_UPDATE=false

RUN pip install --no-cache-dir "pdm[locked]==2.29.0" \
    && groupadd --system app && useradd --system --gid app --home-dir /app app \
    && mkdir -p /app /data && chown app:app /app /data

WORKDIR /app

# Dependencies first, so a code change does not reinstall them.
COPY --chown=app:app pyproject.toml pdm.lock ./
USER app
RUN pdm install --prod --frozen-lockfile --no-editable

# Token counting needs tiktoken's o200k_base table, which tiktoken otherwise
# downloads from an OpenAI-owned blob store on first use (and again after every
# container recreate, as the default cache is a temp dir). Fetch it once here,
# at build time, so the running container never reaches out for it.
ENV TIKTOKEN_CACHE_DIR=/app/.tiktoken
RUN pdm run python -c "import tiktoken; tiktoken.get_encoding('o200k_base')"

COPY --chown=app:app talleyrand ./talleyrand
COPY --chown=app:app docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

# Where the entrypoint keeps a generated JWT_SECRET_KEY. Mount a volume here
# so sessions survive a container recreate.
VOLUME /data

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=30s --retries=6 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/backend/health', timeout=2)"

ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["pdm", "run", "start"]
