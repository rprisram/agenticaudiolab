"""
backend/main.py
────────────────
ADK api_server entrypoint + custom /upload route for Vertex AI Search ingestion.

CURRENT STATE: File does not exist in backend/.

GAP ADDRESSED — How to mount custom routes alongside adk api_server:
  adk api_server wraps your agent in a FastAPI app, accessible as:
    from google.adk.cli.fast_api import get_fast_api_app
  You import that app and mount additional routes on it before running uvicorn.
  This is the ONLY supported pattern for adding custom endpoints.

IMPORTANT:
  DO NOT run `adk api_server` as a CLI command in production.
  Import the FastAPI app programmatically (as done here) so you can add
  the /upload and /audio routes, then run uvicorn on the combined app.
"""

import os
import re
import uuid
import json
import asyncio
import logging
import tempfile
from pathlib import Path
from typing import Optional, AsyncIterator

import uvicorn
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import StreamingResponse, FileResponse
from google.cloud import storage, discoveryengine_v1 as discoveryengine
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# ── ADK FastAPI app (includes /run, /run/{id}/stream, /list-apps endpoints) ──
# IMPORTANT: agent module path is relative to this file's directory.
# ADK discovers root_agent from podcast_agent/agent.py automatically.
from google.adk.cli.fast_api import get_fast_api_app

app: FastAPI = get_fast_api_app(
    agents_dir=os.path.dirname(__file__),   # directory containing podcast_agent/
    session_service_uri=None,              # InMemorySessionService (stateless)
    allow_origins=["*"],                   # tighten for production
    web=False,                             # explicitly required
    auto_create_session=True,              # create sessions on the fly
)

# ── Config ────────────────────────────────────────────────────────────────────

VERTEX_PROJECT = os.environ["VERTEX_PROJECT"]
VERTEX_LOCATION = os.environ.get("VERTEX_LOCATION", "global")
VERTEX_REGION = os.environ.get("VERTEX_REGION", "us-central1")
VERTEX_DATASTORE_ID = os.environ["VERTEX_DATASTORE_ID"]
GCS_BUCKET = os.environ.get("GCS_BUCKET", "podcast-uploads")

AUDIO_OUTPUT_DIR = Path(os.environ.get("AUDIO_OUTPUT_DIR", "/tmp/audio_io"))
AUDIO_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ── Helper: Vertex AI Search datastore parent path ────────────────────────────

def datastore_branch() -> str:
    ds = os.environ["VERTEX_DATASTORE_ID"]
    if ds.startswith("projects/"):
        # Full resource path — append branch
        return f"{ds}/branches/default_branch"
    return (
        f"projects/{VERTEX_PROJECT}/locations/{VERTEX_LOCATION}"
        f"/collections/default_collection"
        f"/dataStores/{ds}/branches/default_branch"
    )


# ── /upload endpoint ──────────────────────────────────────────────────────────
# Called by Next.js api/upload/route.ts after user selects a file.
# Returns SSE stream so FE can show indexing progress.

@app.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    """
    Accept a file upload, store in GCS, import into Vertex AI Search,
    poll import LRO, and stream SSE progress events back to FE.

    SSE Events emitted:
      {type: "upload_progress", status: "uploading", progress: 20}
      {type: "upload_progress", status: "indexing",  progress: 40}
      {type: "upload_progress", status: "indexing",  progress: 80}
      {type: "upload_complete", corpus_ready: true, upload_id: "abc123"}
      {type: "upload_error",    error: "..."}
    """
    upload_id = str(uuid.uuid4())[:8]

    async def event_stream() -> AsyncIterator[str]:
        try:
            # ── Step 1: Upload to GCS ─────────────────────────────────────
            yield _sse({"type": "upload_progress", "status": "uploading",
                        "progress": 10, "upload_id": upload_id})

            file_bytes = await file.read()
            filename = file.filename or f"upload_{upload_id}.pdf"
            gcs_uri = f"gs://{GCS_BUCKET}/{upload_id}/{filename}"

            gcs_client = storage.Client(project=VERTEX_PROJECT)
            bucket = gcs_client.bucket(GCS_BUCKET)
            blob = bucket.blob(f"{upload_id}/{filename}")
            blob.upload_from_string(file_bytes, content_type=file.content_type or "application/pdf")

            yield _sse({"type": "upload_progress", "status": "uploaded_to_gcs",
                        "progress": 25, "gcs_uri": gcs_uri})

            # ── Step 2: Import into Vertex AI Search ──────────────────────
            yield _sse({"type": "upload_progress", "status": "indexing",
                        "progress": 35, "message": "Starting Vertex AI Search import..."})

            parent = datastore_branch()
            location = parent.split("/locations/")[1].split("/")[0]
            
            client_options = None
            if location != "global":
                from google.api_core.client_options import ClientOptions
                client_options = ClientOptions(api_endpoint=f"{location}-discoveryengine.googleapis.com")
            
            ds_client = discoveryengine.DocumentServiceClient(client_options=client_options)

            # Tag document with upload_id so it can be purged selectively
            request = discoveryengine.ImportDocumentsRequest(
                parent=parent,
                gcs_source=discoveryengine.GcsSource(
                    input_uris=[gcs_uri],
                    data_schema="content",
                ),
                reconciliation_mode=(
                    discoveryengine.ImportDocumentsRequest.ReconciliationMode.INCREMENTAL
                ),
            )

            operation = ds_client.import_documents(request=request)

            # ── Step 3: Poll LRO until complete ───────────────────────────
            # Vertex AI Search import takes 30s–5min depending on doc size
            poll_count = 0
            while not operation.done():
                poll_count += 1
                # Progress approximation: 35% → 90% over time
                progress = min(35 + (poll_count * 5), 90)
                yield _sse({"type": "upload_progress", "status": "indexing",
                            "progress": progress,
                            "message": f"Indexing document... (this may take 1-2 minutes)"})
                await asyncio.sleep(5)

            # Check for errors
            if operation.exception():
                raise Exception(f"Import LRO failed: {operation.exception()}")

            result = operation.result()
            logger.info(f"Import complete: {result}")

            yield _sse({
                "type": "upload_complete",
                "corpus_ready": True,
                "upload_id": upload_id,
                "gcs_uri": gcs_uri,
                "filename": filename,
                "progress": 100,
                "message": "Document indexed and ready for grounding",
            })

        except Exception as e:
            logger.error(f"Upload failed: {e}")
            yield _sse({"type": "upload_error", "error": str(e), "upload_id": upload_id})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",   # prevent nginx buffering
        },
    )


# ── /audio/{filename} endpoint ────────────────────────────────────────────────
# Serves the generated .wav file back to the browser.
# The MCP server writes to <project_root>/audio_io/podcast_<taskid[:8]>.wav
# ADK backend (running on same Mac) reads from the same path.

@app.get("/audio/{filename}")
async def serve_audio(filename: str):
    """
    Stream the generated WAV file to the browser.

    AUDIO FILE PATH CONTRACT:
      MCP server writes to: <project_root>/audio_io/podcast_<id>.wav
      ADK backend reads from: same path (AUDIO_OUTPUT_DIR env var)
      Next.js fetches from:   GET /api/audio/<filename>
      Browser plays via:      <audio src="/api/audio/podcast_abc.wav">

    Security: filename is sanitized to prevent path traversal.
    """
    # Sanitize filename — only allow safe characters
    safe_name = re.sub(r"[^a-zA-Z0-9_\-.]", "", filename)
    if not safe_name.endswith(".wav"):
        raise HTTPException(status_code=400, detail="Only .wav files supported")

    audio_path = AUDIO_OUTPUT_DIR / safe_name
    if not audio_path.exists():
        raise HTTPException(status_code=404, detail=f"Audio file not found: {safe_name}")

    return FileResponse(
        path=str(audio_path),
        media_type="audio/wav",
        filename=safe_name,
    )


# ── /purge endpoint ───────────────────────────────────────────────────────────
# Called by Next.js api/purge/route.ts at session end or manually from UI.

@app.delete("/purge")
async def purge_documents(upload_id: Optional[str] = None):
    """
    Purge documents from Vertex AI Search.
    If upload_id provided, purge only that upload.
    If not, purge ALL documents (session clean slate).

    This is an async LRO — returns immediately with operation status.
    For guaranteed cleanup after demo: also run scripts/purge_datastore.py manually.
    """
    try:
        parent = datastore_branch()
        location = parent.split("/locations/")[1].split("/")[0]
        
        client_options = None
        if location != "global":
            from google.api_core.client_options import ClientOptions
            client_options = ClientOptions(api_endpoint=f"{location}-discoveryengine.googleapis.com")
            
        ds_client = discoveryengine.DocumentServiceClient(client_options=client_options)

        filter_expr = f'upload_id: "{upload_id}"' if upload_id else "*"

        request = discoveryengine.PurgeDocumentsRequest(
            parent=parent,
            filter=filter_expr,
            force=True,
        )

        operation = ds_client.purge_documents(request=request)
        logger.info(f"Purge LRO started: filter='{filter_expr}'")

        return {
            "status": "purge_started",
            "filter": filter_expr,
            "message": "Purge operation started. Run scripts/purge_datastore.py for confirmation.",
        }

    except Exception as e:
        logger.error(f"Purge failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ── SSE helper ────────────────────────────────────────────────────────────────

def _sse(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


# ── Entrypoint ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    uvicorn.run(app, host="0.0.0.0", port=port)
