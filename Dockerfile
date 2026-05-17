# Stage 1: Build Next.js Frontend
FROM node:20-alpine AS fe-builder
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ .
# Disable telemetry
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

# Stage 2: Final Runtime Image (Python + Node)
FROM python:3.11-slim AS runner

# Install Node.js in the Python environment
RUN apt-get update && apt-get install -y curl && \
    curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && \
    apt-get install -y nodejs && \
    apt-get clean

WORKDIR /app

# Setup Python ADK Backend
# Install uv for fast python dependency resolution
RUN pip install uv
COPY backend/requirements.txt ./backend/
# Use uv to install python dependencies system-wide
RUN uv pip install --system -r backend/requirements.txt

# Copy backend source code
COPY backend/ ./backend/

# Copy Next.js Standalone files from Stage 1
# The standalone output requires public and .next/static folders separately
COPY --from=fe-builder /frontend/.next/standalone ./frontend/
COPY --from=fe-builder /frontend/public ./frontend/public
COPY --from=fe-builder /frontend/.next/static ./frontend/.next/static

# Copy and setup startup script
COPY start.sh .
RUN chmod +x start.sh

# Environment variables for Cloud Run and Next.js
ENV PORT=8080
ENV HOSTNAME="0.0.0.0"
ENV NEXT_TELEMETRY_DISABLED=1

EXPOSE 8080

CMD ["./start.sh"]
