#!/usr/bin/env bash
# What each single-page site answers, asked on the host itself (127.0.0.1 is on the scanner jail's ignore list;
# the same paths asked from outside get the asker banned). Usage: ./snap.sh [extra site ...] > file
set -u
sites="$(for f in $(grep -lE '^\s*include\s+/etc/nginx/snippets/seo-crawl-defaults.conf;' /etc/nginx/sites-enabled/* /etc/nginx/conf.d/* 2>/dev/null); do
  grep -hE '^\s*server_name' "$f" | head -1 | sed -E 's/^\s*server_name\s+//; s/;.*//' | awk '{print $1}'; done | sort -u) $*"
for site in $sites; do
  for path in / /no-such-page-xyz /robots.txt /sitemap.xml /.well-known/agent-card.json /.well-known/ai-market.json \
              /.well-known/no-such-file /.aicom/backup-status.json /.env.local /.git/HEAD /app/.env /.pypirc; do
    printf '%s %s %s\n' "$site" "$path" "$(curl -sk -o /dev/null -m 12 -w '%{http_code} %{size_download}' --resolve "$site:443:127.0.0.1" "https://$site$path")"
  done
done
