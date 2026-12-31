# openazimuth.com blocks removed from metis-nginx on skopos-vps · 25 December 2026 UTC

Owner: «openazimuth.com: на skopos-vps остался блок этого сайта, — убери».

- The site and `demo.openazimuth.com` live on another host: DNS points there, both answer 200 from it, and it does not
  proxy back. Here the folder was empty and the site answered 403 and 500 to anyone who forced the address; the demo
  block fell through to a cite desk's page.
- The four blocks (HTTP and HTTPS of both names) had been removed on 11 September and were back by 14 September: they had
  stayed in `metis/deploy/nginx.conf`. They are cut from that template too, its header says so, and
  `tests/test_nginx_hidden_paths.py` fails if they return.
- 20:30:54 UTC: file rewritten in place, `nginx -t` passed, reloaded, the container kept running. Sixteen paths of
  thirteen names before and after: nothing changed on the other sites. All ten other sites and the three azimuth names
  answer 200 from outside.

Left on the host: the empty mounted folder `/var/www/openazimuth-landing` and the Docker network `azimuth_default`, which
the container is still attached to.

## The certificate, deleted at 20:40 UTC

Owner: «Удали сертификат». `certbot delete --cert-name openazimuth.com` in `/var/lib/metis/letsencrypt`. It had expired on
28 October, nginx did not read it, and the new host serves another one. No copy was kept: the key served nobody.

It was not harmless. The weekly job (root's crontab, Monday 03:00 host time) is `certbot renew … && nginx -s reload &&
/opt/mail/sync-tls.sh`. With this name in the list the first step exits 1 (run by hand just before the deletion: "Failed
to renew certificate openazimuth.com"), so the other two never ran on a week when it was tried. Right after the deletion
the same step exits 0. The four other certificates are as before, each matches its key; certbot only noted in their
settings when to ask next.

**Found, and fixed at 20:55 UTC (owner: «Обнови сейчас»):** the mail server of emberlinedesk.com served a certificate that
had expired on 13 December, on ports 25, 465, 587 and 993. A valid one had been on the host since 16 November; the last
copy to the mail server was of 28 September. `/opt/mail/sync-tls.sh`, the last step of the weekly chain, was run by hand:
the server took the new files without a restart, and all four ports serve the certificate valid to 13 February 2027.

Kit on the host: `/root/metis-nginx-azimuth-remove-20261225`; the way back was `./skopos.sh rollback`;
since the certificate is gone it fails its test (the old blocks name it), so a new certificate would come first. The older kit of the
same day (`nginx-hidden-paths-skopos-20261225`) must not be rolled back any more: its copy has these blocks.
