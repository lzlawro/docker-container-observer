# Use recent Python
FROM python:3.13-slim

# Avoid buffering so logs appear immediately
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Create app dir
WORKDIR /app

# Install deps first (better layer caching)
COPY requirements.txt ./
RUN pip install -r requirements.txt

# Copy code
COPY monitor/ ./monitor/

# Default scan interval can be overridden at runtime
ENV INTERVAL_SECONDS=10 \
    INCLUDE_NON_RUNNING=true

# Run the logger
CMD ["python", "-m", "monitor.main"]
