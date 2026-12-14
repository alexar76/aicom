ARG BASE
FROM ${BASE}
ARG RUN_USER=hub
USER root
COPY wheels/ /opt/hub3229/
COPY activate.py /opt/hub3229/
RUN cd /opt/hub3229 && sha256sum -c SHA256SUMS && python -m pip install --no-index --no-deps --force-reinstall --no-cache-dir --disable-pip-version-check aimarket_hub-3.22.9-py3-none-any.whl && python -IB activate.py && python -m pip check
USER ${RUN_USER}
LABEL org.opencontainers.image.version="3.22.9" ai.market.release.wheel.sha256="85cc0b0cdb384f985c374a09425489e795914941789de43eeeb4fe4400aece6f"
