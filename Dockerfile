# Use a lightweight, CPU-optimized Python base
FROM python:3.11-slim

# Set deterministic environment variables (Critical for tie-breaking stability)
ENV PYTHONHASHSEED=42 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Install essential build tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install dependencies globally as root
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Create a non-root user named 'user' with UID 1000
RUN useradd -m -u 1000 user

# Configure environment variables pointing to the user's home directory
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH

# Switch the container execution context to this user
USER user

# Adjust working directory to $HOME/app
WORKDIR $HOME/app

# Pre-download and cache the transformer model in user's home directory cache
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-large-en-v1.5')"

# Copy the entire codebase with user ownership
COPY --chown=user . $HOME/app

# Expose the mandatory Hugging Face proxy port
EXPOSE 7860

# Update the Streamlit launch command to run on port 7860 with CORS/XSRF protection disabled
CMD ["streamlit", "run", "app.py", "--server.port=7860", "--server.address=0.0.0.0", "--server.enableCORS=false", "--server.enableXsrfProtection=false"]

