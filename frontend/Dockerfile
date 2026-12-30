FROM node:26-bookworm-slim AS build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM caddy:2-alpine
COPY infra/proxy/Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/frontend/dist /srv
RUN adduser -D -u 10001 web && chown -R web /data /config
USER web
EXPOSE 8080
