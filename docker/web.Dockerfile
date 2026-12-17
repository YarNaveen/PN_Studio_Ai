# Web studio: build the React app, serve it with nginx (which also proxies /api to the API).
#   docker build -f docker/web.Dockerfile -t pn-web .
FROM node:24-alpine AS build
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
# App key the API expects (X-API-Key). It ends up in public JS: it identifies our app, it is not a
# password. Real protection = user login tokens + admin flag (docs/SAFETY.md).
ARG VITE_PN_API_KEY=""
ENV VITE_PN_API_KEY=$VITE_PN_API_KEY
RUN npm run build

FROM nginx:1.29-alpine
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /web/dist /usr/share/nginx/html
EXPOSE 80
