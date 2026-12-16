FROM nginxinc/nginx-unprivileged:stable-alpine
COPY --chmod=644 default.conf /etc/nginx/conf.d/default.conf
COPY www/ /srv/www/
EXPOSE 8080
