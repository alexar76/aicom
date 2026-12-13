#!/bin/sh
# Back to the host nginx (OpenSSL 3.0).
rm -f /etc/systemd/system/nginx.service.d/zz-pq-container.conf
systemctl daemon-reload
systemctl stop nginx
rm -f /run/nginx.pid
systemctl start nginx
