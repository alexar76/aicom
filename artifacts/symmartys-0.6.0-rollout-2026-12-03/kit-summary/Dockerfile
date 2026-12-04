# SYMMARTYS 0.6.0 + the card's summary names a card by its identifier when VIES publishes no name (Germany, Spain).
# FROM the running symmartys:0.6.0-cv-20261203; one file.
ARG BASE
FROM ${BASE}
COPY files/counterparty.py /usr/local/lib/python3.11/site-packages/symmartys/counterparty.py
RUN python -c "import symmartys.counterparty"
