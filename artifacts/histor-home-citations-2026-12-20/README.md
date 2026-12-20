# Home page research citations · 20 December 2026

The five links and their styles live in histor/docs/landing/index.html.
The sources are ToolVisor v1, reference 5, and The Name Is Not the Tool
v1, reference 50. Both list their affiliations on the first page.

The running 0.14.18 container is still crawling and its root is read-only.
For this deployment apply citations.patch to the site after the navigation
patch in ../histor-research-nav-2026-12-20. The nginx config before this
change has SHA-256 6444ab1aac546817b0ae73891500d2eb5fab6fcc8885548cd1344ca1ee6c0cfc.
The root location now supplies the citation and the previous navigation
until the upstream ships both. All three substitutions only match older
tags. Test nginx, reload and compare the public page with the main
template after substituting its HISTOR:BASE marker.

Retire the temporary root location once the **upstream** on port 9491
has both the navigation and the paragraph containing Microsoft and Meta.
Retain the catch-all location. Test nginx and reload after removal.
