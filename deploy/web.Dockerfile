# Frontend compilado + Caddy (HTTPS con Let's Encrypt, sirve la SPA y hace de proxy del backend).
# Se construye desde la raíz del repositorio (lo hace deploy/docker-compose.yml).

FROM node:22-bookworm-slim AS build
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build -- --configuration production

FROM caddy:2-alpine
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=build /src/dist/gogaming/browser /srv
