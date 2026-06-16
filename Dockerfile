# Use a lightweight, CPU-optimized Python base
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Set deterministic environment variables (Critical for tie-breaking stability)
ENV PYTHONHASHSEED=42
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Install essential build tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install dependencies
# The --extra-index-url in requirements.txt ensures the CPU wheel is used
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy the entire codebase
COPY . .

# The Stage 3 Sandbox execution command (Strictly Online Mode)
# This assumes data/precomputed_embeddings.npy is already generated offline
CMD ["python", "run_pipeline.py", "--mode", "online"]
