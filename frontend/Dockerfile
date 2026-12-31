# frontend/Dockerfile

# Stage 1: Build the React App
FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

# Stage 2: Serve with Nginx
FROM nginx:stable-alpine
COPY --from=build /app/dist /usr/share/nginx/html

ARG NGINX_CONFIG=nginx.conf
COPY nginx.health.conf /etc/nginx/conf.d/00-health.conf
COPY nginx.site.inc /etc/nginx/academicflow.inc
COPY ${NGINX_CONFIG} /etc/nginx/conf.d/default.conf

EXPOSE 80 8443
CMD ["nginx", "-g", "daemon off;"]
