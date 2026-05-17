# Agentic Audio Lab - High-Performance Podcast Pipeline

Agentic Audio Lab is a state-of-the-art, high-performance agentic podcast generation platform. Built on the **Google Agent Development Kit (ADK)** and containerized for **Google Cloud Run**, it orchestrates specialized, parallel AI agents to ingest user documents, ground scripts using real-time search, write highly engaging dual-host screenplays, and synthesize broadcast-quality audio.

Audio generation is offloaded securely to an Apple Silicon Mac running MLX-optimized Kokoro TTS via Model Context Protocol (MCP) using a **`zrok` reserved tunnel**, securing the cloud-to-local boundary while achieving zero warm-instance cloud compute costs.

---

## 🚀 Key Architectural Features & Breakthroughs

### 1. Eradicating the "Two-Hop" Latency Tax (~38s → ~10s)
Standard LLM agent wrappers for deterministic tools (like search and entity extraction) introduce massive latencies, as the LLM spends critical seconds deciding whether to run a tool, executing it, and summarizing its response. 
* **The Solution**: We implemented a custom `StreamingDirectAgent` and `DirectToolAgent` pattern. By bypassing intermediate LLM token-generation cycles for deterministic actions, we collapsed the retrieval flow into a single step.
* **The Result**: Total ingestion-to-script retrieval time crashed from **38.2s** to **~10.2s** while preserving 100% of OpenTelemetry (OTel) traces and native ADK evaluation compatibility.

### 2. High-Fidelity Local TTS via FastMCP & `zrok`
Audio synthesis runs locally on Apple Silicon utilizing an MLX-optimized Kokoro TTS server.
* **Starlette-based FastMCP**: Exposes a robust local SSE-transport Model Context Protocol server.
* **Proxy-Resilient Tunneling**: Protected by private `X-API-Key` headers, running securely over a `zrok` reserved share (`ttsserver8001`) with aggressive DNS rebinding protection disabled to handle dynamic subdomains.
* **Launchd Daemons**: Configured macOS background plists automatically maintain the Kokoro python server and `zrok` tunnel, surviving reboots and system sleeps.

### 3. Server-Sent Events (SSE) & The Relay Pattern
To ensure a premium, highly responsive user interface:
* The backend leverages `LongRunningFunctionTool` (Relay Pattern) to asynchronously yield granular execution events (e.g., search queries, named-entity extractions, writing progress) as standard Server-Sent Events (SSE).
* The Next.js frontend catches these events, updating status indicators, progress bars, and rendering the script dialogue line-by-line as it's being synthesized.

### 4. Direct GCS V4 Signed URL Playback
* To run the backend on **stateless, scale-to-zero Cloud Run containers**, we decoupled local disk writes.
* The local FastMCP server uploads completed WAV/MP3 files directly to a secure **Google Cloud Storage (GCS)** bucket.
* It returns a cryptographically secure, time-limited **GCS V4 Signed URL** directly to the ADK orchestrator. The frontend's premium AudioPlayer streams audio directly from this Cloud URL, eliminating loopback disk overhead.

### 5. Loopback Multiplexed Monolithic Container
Deploying the React frontend and Python backend as separate containers would double serverless base costs and cold starts.
* **Internal Proxy Loopback**: We built a multi-stage Dockerfile that packages Next.js 15 and Python 3.11 into a *single scalable container*.
* Next.js acts as the public-facing gateway (listening on port 3000) and proxies API or SSE requests internally to the Python ADK backend listening on loopback (`127.0.0.1:8080`).
* **SIGHUP & Read-Only Fixes**: The custom `start.sh` mounts audio directories to `/tmp/audio_io` (bypassing Cloud Run's read-only filesystem sandbox) and runs Next.js in the foreground to prevent the Linux kernel from issuing SIGHUP process termination signals to the background Python daemon.

---

## 📊 System Architecture

```mermaid
graph TD
    %% Frontend Interaction
    User([User / Browser]) <-->|HTTPS / SSE| NextJS[Next.js 15 Monolith Port 3000]
    
    %% Internal Monolith Loopback
    subgraph CloudRun ["Google Cloud Run Monolith Container"]
        NextJS <-->|Internal Proxy Loopback:8080| FastAPI[ADK FastAPI Server]
        FastAPI <-->|ADK Orchestration| ParallelAgent[Parallel Ingestion Agent]
        
        %% Parallel Grounding Tools
        ParallelAgent <-->|Vertex Search| VertexStore[(Vertex AI Datastore)]
        ParallelAgent <-->|Google Search| GoogleSearch[Google Search API]
        ParallelAgent <-->|NER Extractor| Gemini[Gemini 2.5 Flash]
    end
    
    %% Local MCP & Tunneling
    FastAPI <-->|MCP Client via zrok Tunnel| ZrokTunnel{{zrok Secure SSE Tunnel}}
    
    subgraph LocalMac ["Local Apple Silicon Mac"]
        ZrokTunnel <-->|SSE Port 8001 / X-API-Key| FastMCP[Starlette FastMCP Server]
        FastMCP <-->|MLX Synthesis| Kokoro[Kokoro MLX TTS Engine]
    end
    
    %% Cloud Audio Playback
    FastMCP -->|Upload WAV| GCSBucket[(GCS Audio Bucket)]
    FastMCP -->|Generate V4 URL| FastAPI
    User <-->|Stream Audio Playback| GCSBucket
```

---

## 📁 Directory Structure

```text
├── backend/                   # Python ADK Application
│   ├── podcast_agent/         # Core Multi-Agent & Tool implementations
│   │   ├── agent.py           # Primary Pipeline Orchestrator (ParallelAgent)
│   │   ├── sub_agents/        # Sub-agents (tts_agent.py, script_agent.py)
│   │   └── tools/             # Grounding tools (Vertex Search, Google Search, NER)
│   ├── main.py                # FastAPI wrapper serving ADK endpoints
│   ├── requirements.txt       # Backend Python dependencies
│   └── Dockerfile             # ADK standalone build configuration
├── frontend/                  # Next.js 15 Web Application
│   ├── app/                   # App Router pages and API routes
│   │   ├── api/audio/[file]   # Playback Proxy endpoints
│   │   └── page.tsx           # Glassmorphic pipeline orchestrator UI
│   └── package.json           # Frontend dependencies
├── mcp_tts_server/            # Local FastMCP Audio Synthesis Server
│   ├── server.py              # Kokoro MLX FastMCP server (FastAPI/SSE)
│   ├── verify_tunnel.py       # Helper tool to test zrok/SSE endpoints
│   └── requirements.txt       # Local MLX/GCP dependencies
├── deploy/                    # GCP Deployment scripts
│   ├── cloudbuild-monolith.yaml # Monolithic multi-stage deployment manifest
│   ├── cloudbuild-backend.yaml  # Standalone backend Cloud Build
│   └── cloudbuild-frontend.yaml # Standalone Next.js Cloud Build
├── scripts/                   # System automation
│   └── purge_datastore.py     # Vertex AI search index utility
├── com.podcast.mcp.plist.copy # Launchd plist template for local FastMCP
├── com.podcast.zrok.plist.copy# Launchd plist template for local zrok Share
├── start.sh                   # Monolith boot manager (Next.js + FastAPI daemon)
└── ReadMe.md                  # System Documentation
```

---

## 🛠️ Local Installation & Configuration

### 1. Prerequisites
* Install **`uv`** for Python package management: `curl -LsSf https://astral.sh/uv/install.sh | sh`
* Install **Node.js 20+** and **npm** for the Next.js interface.
* Install and enable **`zrok`** for secure localhost tunneling.

---

### 2. Local MCP Server Setup (macOS)
1. **Initialize Environment**:
   Create `mcp_tts_server/.env` and specify a high-entropy secret key:
   ```env
   MCP_API_KEY=your_high_entropy_api_key_here
   # If uploading synthesized segments directly to GCS:
   GOOGLE_APPLICATION_CREDENTIALS=/path/to/gcp-sa-key.json
   GCS_BUCKET=your-gcs-audio-bucket-name
   ```
2. **Start the server locally**:
   ```bash
   cd mcp_tts_server
   uv venv
   source .venv/bin/activate
   uv pip install -r requirements.txt
   python server.py --transport sse --port 8001
   ```
3. **Expose the server via zrok**:
   Create a reserved share for stability and expose port 8001:
   ```bash
   zrok reserve public 127.0.0.1:8001 --backend-mode proxy
   zrok share reserved ttsserver8001
   ```
4. **Daemonize as a macOS Background Service (Optional)**:
   Rename the plist templates, update the path strings to match your username/paths, and register them with launchd:
   ```bash
   cp com.podcast.mcp.plist.copy ~/Library/LaunchAgents/com.podcast.mcp.plist
   cp com.podcast.zrok.plist.copy ~/Library/LaunchAgents/com.podcast.zrok.plist
   launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.podcast.mcp.plist
   launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.podcast.zrok.plist
   ```

---

### 3. Backend ADK Setup
1. **Initialize Environment**:
   Create `backend/.env` with the appropriate GCP variables and MCP configuration:
   ```env
   VERTEX_PROJECT=your-gcp-project-id
   VERTEX_DATASTORE_ID=your-vertex-search-datastore-id
   MCP_TUNNEL_URL=https://ttsserver8001.share.zrok.io
   MCP_API_KEY=your_high_entropy_api_key_here
   GCS_BUCKET=your-gcs-audio-bucket-name
   ```
2. **Start FastAPI Backend**:
   ```bash
   cd backend
   uv venv
   source .venv/bin/activate
   uv pip install -r requirements.txt
   uv run python main.py
   ```

---

### 4. Frontend Next.js Setup
1. **Initialize Environment**:
   Create `frontend/.env.local` to point to the FastAPI ADK backend:
   ```env
   ADK_BACKEND_URL=http://localhost:8080
   ```
2. **Launch Dev Server**:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
3. Open `http://localhost:3000` to interact with the premium glassmorphic UI.

---

## ☁️ Production Deployment (Google Cloud Run)

To deploy the unified monolith container to Cloud Run using **GCP Cloud Build**:

### 1. Provision Secret Manager Keys
Ensure the following secrets are created in GCP Secret Manager to keep configurations secure:
* `MCP_API_KEY`
* `MCP_TUNNEL_URL`
* `VERTEX_PROJECT`
* `VERTEX_DATASTORE_ID`
* `GCS_BUCKET`

### 2. Configure Cloud Run Service Account IAM
Your Cloud Run service account needs proper roles to pull from Secret Manager, view GCS files, and query Vertex Search:
```bash
# Grant Secret Accessor
for SECRET in MCP_API_KEY MCP_TUNNEL_URL VERTEX_PROJECT VERTEX_DATASTORE_ID GCS_BUCKET; do
  gcloud secrets add-iam-policy-binding $SECRET \
    --member="serviceAccount:your-cloud-run-sa@your-project.iam.gserviceaccount.com" \
    --role="roles/secretmanager.secretAccessor"
done

# Grant Vertex & GCS Access
gcloud projects add-iam-policy-binding your-project-id \
  --member="serviceAccount:your-cloud-run-sa@your-project.iam.gserviceaccount.com" \
  --role="roles/discoveryengine.admin"
  
gcloud projects add-iam-policy-binding your-project-id \
  --member="serviceAccount:your-cloud-run-sa@your-project.iam.gserviceaccount.com" \
  --role="roles/storage.objectViewer"
```

### 3. Build & Deploy Monolith
Run the monolithic trigger using Cloud Build:
```bash
gcloud builds submit --config deploy/cloudbuild-monolith.yaml .
```
This builds the Next.js and Python assets into a single multiplexed image, registers the environment configurations securely from Secret Manager, and deploys it as a zero-scaling Cloud Run service.
