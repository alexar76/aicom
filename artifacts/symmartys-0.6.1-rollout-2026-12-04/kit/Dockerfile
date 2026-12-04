# SYMMARTYS 0.6.1, 2026-12-04: calendar.check needs a country or a market (anyOf; DE an example, not a default),
# company.lookup describes company_number for the registers on offer. FROM the running symmartys:0.6.0-cv2-20261203;
# two files in site-packages.
ARG BASE
FROM ${BASE}
COPY files/ /usr/local/lib/python3.11/site-packages/symmartys/
RUN python -c "import symmartys, symmartys.capabilities; assert symmartys.__version__ == '0.6.1'"
