# modelmarket-hub (apex, 2026-12-20): version 3.23.2, and llms.txt as in main (fa013db88: eSIM prices "by country").
# FROM the running hub image (nb-llms-20261220), whose other modules equal main d52f26381.
ARG BASE
FROM ${BASE}
COPY files/__init__.py /app/aimarket_hub/__init__.py
COPY files/llms.txt /app/aimarket_hub/static/llms.txt
RUN python3 -c "import aimarket_hub; assert aimarket_hub.__version__ == '3.23.2', aimarket_hub.__version__"
