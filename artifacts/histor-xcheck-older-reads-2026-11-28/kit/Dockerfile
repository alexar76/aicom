# FROM the image the `latest` tag names (the running app plus the witness-interval change); four files of aicom main:
# the timeline around a past moment (`?at=`), and the cross-checks that use it, retry across a restart and wait out
# a stated rate limit.
ARG BASE
FROM ${BASE}
COPY overlay/histor/app.py overlay/histor/store.py overlay/histor/digest_xcheck.py overlay/histor/fingerprint_xcheck.py /app/histor/
