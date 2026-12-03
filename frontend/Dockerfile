# Production image for the frontend: the static build served by nginx, which
# also proxies /backend/ to the backend container so the whole app lives on
# one origin and one port. Used by docker-compose.selfhost.yml; the dev
# compose uses dev.Dockerfile (Vite dev server) instead.
FROM node:22.21.1-alpine AS build

WORKDIR /app
RUN npm install -g pnpm@9.15.9

COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

COPY . .

# Vite reads these at build time (see src/config/constants.ts).
#   VITE_BACKEND_SAME_ORIGIN — call the API on the page's own origin (nginx
#                              proxies it), so the port is not baked in.
#   VITE_AUTH_MODE           — must match the backend's AUTH_MODE.
ARG VITE_BACKEND_SAME_ORIGIN=true
ARG VITE_AUTH_MODE=local
ENV VITE_BACKEND_SAME_ORIGIN=$VITE_BACKEND_SAME_ORIGIN \
    VITE_AUTH_MODE=$VITE_AUTH_MODE
RUN pnpm run build


FROM nginx:1.28-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80
