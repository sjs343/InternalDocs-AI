# Build stage: compile the React app to static files.
FROM node:20-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .

# Vite inlines env vars into the built JS at build time, not runtime — so
# this has to be a build arg, not something read from a container env var
# later. It must be a URL reachable from the *browser*, not from inside the
# Docker network (the browser is what actually calls the API).
ARG VITE_API_BASE_URL=http://localhost:8000
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
RUN npm run build

# Serve stage: a tiny image that just serves the static build.
FROM nginx:1.27-alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
