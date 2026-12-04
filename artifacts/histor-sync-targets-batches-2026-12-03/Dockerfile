# FROM the image histor-histor-1 runs (3d17c550): crawler.py with the registry listing written in batches of 500
# rows, each its own transaction (it was one transaction for the whole harvest, about four minutes of row locks on
# every row of targets).
ARG BASE
FROM ${BASE}
COPY overlay/histor/crawler.py /app/histor/
LABEL org.opencontainers.image.revision=6ddf16feb
