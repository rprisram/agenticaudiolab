FROM python:3.11-slim

# Install uv for fast dependency resolution (10-100x faster than pip)
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

WORKDIR /app

# Install dependencies first (layer cache — only invalidated if requirements change)
COPY requirements.txt .
RUN uv pip install --system --no-cache -r requirements.txt

# Copy application code
COPY . .

# Cloud Run injects PORT env var; default to 8080
ENV PORT=8080
ENV PYTHONUNBUFFERED=1

# Run main.py directly (not adk api_server CLI) so /upload and /audio routes are included
CMD ["python", "main.py"]
