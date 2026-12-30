# Website: nginx running as a normal user (not root), read-only at run time
FROM nginxinc/nginx-unprivileged:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY security-headers.conf security-headers-admin.conf security-headers-shared.conf /etc/nginx/
COPY dist /usr/share/nginx/html
EXPOSE 8080
