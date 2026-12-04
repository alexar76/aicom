# FROM the image the dioscuri container runs (cb6af09c, aicom-security:dioscuri-bsky-20261113): four compiled files of
# aicom main c37290c23. index.js, keryx/blog.js, keryx/index.js: a second Atom feed (KERYX_NUMBERS_FEED_URL) is announced
# as title and link, with its own state file. mnemosyne/chunker.js: the HTML stripping of 2026-11-30 (the one file
# in which the running image was behind main).
ARG BASE
FROM ${BASE}
COPY --chown=node:node dist/index.js /app/dist/index.js
COPY --chown=node:node dist/keryx/blog.js /app/dist/keryx/blog.js
COPY --chown=node:node dist/keryx/index.js /app/dist/keryx/index.js
COPY --chown=node:node dist/mnemosyne/chunker.js /app/dist/mnemosyne/chunker.js
LABEL org.opencontainers.image.revision=c37290c23
