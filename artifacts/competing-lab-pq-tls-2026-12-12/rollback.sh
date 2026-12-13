#!/bin/sh
# Back to the host nginx (OpenSSL 3.0).
rm -f /etc/systemd/system/nginx.service.d/zz-pq-container.conf
cp /root/nginx-pq-20261212/logrotate-nginx.before /etc/logrotate.d/nginx
systemctl daemon-reload
systemctl restart nginx
