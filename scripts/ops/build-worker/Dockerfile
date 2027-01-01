# The image every isolated job runs in: the factory's own Python, packages, Node and npm, so a check
# means the same here as in the factory (Chromium too: products test their pages with it). None of the factory's code, tools or settings.
#
#   docker build --pull=false --network none --build-arg FACTORY_IMAGE=<factory image> -t aicom-build-job:<date> .
#
# It shares its layers with the factory image and costs almost no disk. What is removed below stays in
# those lower layers, where no process of a job can reach it.
ARG FACTORY_IMAGE=set-me-with-build-arg
FROM ${FACTORY_IMAGE}
USER root
# An image committed from a running container carries its settings. Jobs would inherit them, so stop.
RUN ! env | cut -d= -f1 | grep -E 'KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL|DATABASE_URL|MNEMONIC'
RUN install -d -m 0755 /opt/aicom-job
COPY --chmod=644 sandbox_init.py /opt/aicom-job/init.py
RUN find /app -mindepth 1 -maxdepth 1 ! -name venv ! -name ms-playwright -exec rm -rf {} + \
 && rm -rf /root /home /tmp /var/tmp /var/cache /var/log /var/lib/apt /run/secrets /run/docker.sock \
           /usr/local/bin/docker /usr/local/libexec/docker /usr/share/doc /usr/share/man \
 && install -d -m 0700 /root && install -d -m 1777 /tmp /var/tmp && install -d /home /var/cache /var/log \
 && install -d -o 10001 -g 10001 -m 0700 /scratch \
 && install -d -m 0755 /app/data/code /app/data/isolated_work
ENV NEXT_TELEMETRY_DISABLED=1
HEALTHCHECK NONE
USER 10001:10001
WORKDIR /scratch
ENTRYPOINT ["/app/venv/bin/python3", "-I", "/opt/aicom-job/init.py"]
CMD []
