# SYMMARTYS 0.6.0, 2026-12-03 (aicom main 1d716d1c9 + 02a7e66ad): company.verify@v1, the expiring cache, company_number.
# Built FROM the running image (aicom-security:symmartys-hc-live-20261031, the 10-31 security overlay) so its OS
# updates stay; the package is installed in site-packages, not run from the host's source tree.
ARG BASE
FROM ${BASE}
COPY files/ /usr/local/lib/python3.11/site-packages/symmartys/
RUN python -c "import symmartys, symmartys.counterparty, symmartys.cache; assert symmartys.__version__ == '0.6.0'"
LABEL org.opencontainers.image.revision=02a7e66ad
