#!/bin/bash

# 1. Start the Google ADK Backend in the background with SIGHUP protection
# We bind it to localhost:8000 so it isn't exposed directly to the web
echo "Starting Google ADK Backend on port 8000..."
cd /app/backend
PORT=8000 nohup /usr/local/bin/python -u main.py >/dev/stdout 2>/dev/stderr &

# Wait a moment for the backend to initialize
sleep 10

# 2. Start the Next.js Frontend in the foreground
# Tell the frontend API routes to talk to the local background process
export ADK_BACKEND_URL=http://127.0.0.1:8000

# Keep the public PORT (injected by Cloud Run, e.g. 8080)
# If PORT is not set in the environment, default it to 8080
export PORT=${PORT:-8080}
export HOSTNAME="0.0.0.0"

echo "Starting Next.js Frontend on port $PORT..."
cd /app/frontend

# Start the standalone Next.js server in the foreground
node server.js
