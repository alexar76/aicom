# HISTOR home navigation · 2026-12-20

The durable change is in histor/docs/landing/index.html. The running 0.14.18
image has a read-only filesystem. The first v2 crawl was still in progress,
so the home page gets the same two insertions via nginx until the next
application release. No change to /assets, the API, or log routes.

The site before this change matches the v2 takeover's nginx-histor.switch
(SHA-256 ad7ff342a2945d0c2cabec9fbeb46346a4f7b40f11fb5413bc45b69a4066e7e6).
The running index matches 136b83f396187c3aa09a945dcfbd9b01c94e3a80fa0ad86f108c2132a08d9c12.
Apply home.patch to that site, test nginx, then reload. The patch only
matches the old tags, so the new image can take over without duplicate links.

Once the upstream at http://127.0.0.1:9491/ contains class="research-link",
remove the exact location block marked HISTOR research navigation, test nginx
and reload. Keep the existing catch-all location and any subsequent updates.
