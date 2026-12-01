FROM nginx:1.27-alpine
RUN apk add --no-cache apache2-utils
COPY default.conf /etc/nginx/conf.d/default.conf
COPY 18-auth.sh /docker-entrypoint.d/18-auth.sh
RUN chmod +x /docker-entrypoint.d/18-auth.sh
