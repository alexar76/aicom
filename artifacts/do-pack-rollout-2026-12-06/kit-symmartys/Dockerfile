# SYMMARTYS 0.6.2 (2026-12-06): vuln.cve.lookup@v1 (NVD).
ARG BASE
FROM ${BASE}
COPY files/ /usr/local/lib/python3.11/site-packages/symmartys/
RUN python -c "import symmartys, symmartys.cve, symmartys.capabilities; assert symmartys.__version__=='0.6.2'; assert any(c.capability_id=='vuln.cve.lookup@v1' for c in symmartys.capabilities.build_spec(public_url='http://x').capabilities)"
