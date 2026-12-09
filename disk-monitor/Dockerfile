# hadolint global ignore=DL3008
FROM python:3.13-slim

RUN apt-get update && apt-get install -y --no-install-recommends ioping \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY app/requirements.txt .
RUN pip install --no-cache-dir --require-hashes -r requirements.txt

COPY --chmod=755 app/disk-monitor.py .

EXPOSE 8000

# Runs as root: ioping reads the raw block device
CMD ["python", "disk-monitor.py"]
