FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
# Exact versions are pinned in package.json; uses the lock file too when present.
RUN if [ -f package-lock.json ]; then npm ci; else npm install; fi
COPY . .
RUN npm test && npm run build

FROM nginx:1.27-alpine
ENV PORT=8080 API_URL=http://backend:8080
# Only substitute our variables; leave nginx's own $uri, $host etc. untouched.
ENV NGINX_ENVSUBST_FILTER="^(PORT|API_URL)$"
COPY nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
