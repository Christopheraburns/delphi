FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DELPHI_DATA_DIR=/data
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/delphi
COPY pyproject.toml requirements.txt ./
COPY delphi ./delphi
COPY doctrine ./doctrine
COPY evaluators ./evaluators
COPY start.sh ./start.sh
RUN pip install --no-cache-dir . && mkdir -p /data && chown 65532:65532 /data && chmod +x /opt/delphi/start.sh
USER 65532:65532
EXPOSE 8080
CMD ["/opt/delphi/start.sh"]
