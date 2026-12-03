# The whole app in one image: the frontend build served by the backend process
# (talleyrand.site), on one port and one origin. For a platform that runs a
# single container, such as a Render web service. It still needs a MongoDB to
# talk to (MONGODB_URL); see "Deploy as one service" in the README.
#
# The other images are for other shapes: docker-compose.selfhost.yml builds
# backend/Dockerfile and frontend/Dockerfile (nginx in front), and the dev
# compose uses the two dev.Dockerfiles.

# How people sign in. One build argument sets both halves, because the login
# page is built for one mode and must match the server: "password" (the
# accounts in AUTH_USERS), "local" (no sign-in; never on a public address) or
# "google".
ARG AUTH_MODE=password


FROM node:22.21.1-alpine AS frontend

WORKDIR /app
RUN npm install -g pnpm@9.15.9

COPY frontend/package.json frontend/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

COPY frontend/ .

# Vite reads these at build time (see frontend/src/config/constants.ts).
ARG AUTH_MODE
ENV VITE_BACKEND_SAME_ORIGIN=true \
    VITE_AUTH_MODE=$AUTH_MODE
RUN pnpm run build


FROM python:3.13.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PDM_CHECK_UPDATE=false

RUN pip install --no-cache-dir "pdm[locked]==2.29.0" \
    && groupadd --system app && useradd --system --gid app --home-dir /app app \
    && mkdir -p /app /data && chown app:app /app /data

WORKDIR /app

# Dependencies first, so a code change does not reinstall them.
COPY --chown=app:app backend/pyproject.toml backend/pdm.lock ./
USER app
RUN pdm install --prod --frozen-lockfile --no-editable

# Token counting needs tiktoken's o200k_base table; fetch it at build time so
# the running container never downloads it (see backend/Dockerfile).
ENV TIKTOKEN_CACHE_DIR=/app/.tiktoken
RUN pdm run python -c "import tiktoken; tiktoken.get_encoding('o200k_base')"

COPY --chown=app:app backend/talleyrand ./talleyrand
COPY --chown=app:app backend/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
COPY --from=frontend --chown=app:app /app/dist ./frontend_dist

ARG AUTH_MODE
ENV AUTH_MODE=$AUTH_MODE \
    FRONTEND_DIST=/app/frontend_dist

# Platforms that assign the port say so in PORT; 8000 otherwise.
EXPOSE 8000
ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["sh", "-c", "exec pdm run uvicorn talleyrand.site:create_app --factory --host 0.0.0.0 --port ${PORT:-8000}"]
