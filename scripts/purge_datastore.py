#!/usr/bin/env python3
"""
purge_datastore.py — Purge all documents from a Vertex AI Search data store.

Usage:
    python scripts/purge_datastore.py                             # purge ALL documents
    python scripts/purge_datastore.py --filter 'upload_id="abc"' # purge by tag filter
    python scripts/purge_datastore.py --dry-run                   # count only, no delete

Requirements:
    pip install google-cloud-discoveryengine

Auth:
    gcloud auth application-default login
    (or set GOOGLE_APPLICATION_CREDENTIALS to a service account key)
"""

import argparse
import os
import time

from google.cloud import discoveryengine_v1 as discoveryengine

# ── Config — override via env vars or edit directly ──────────────────────────
PROJECT_ID    = os.getenv("VERTEX_PROJECT", "YOUR_PROJECT_ID")
LOCATION      = os.getenv("VERTEX_LOCATION", "global")   # "global", "us", or "eu"
DATA_STORE_ID = os.getenv("VERTEX_DATASTORE_ID", "YOUR_DATASTORE_ID")
# ─────────────────────────────────────────────────────────────────────────────


def purge_documents(filter_str: str = "", dry_run: bool = False) -> None:
    client = discoveryengine.DocumentServiceClient()

    parent = (
        f"projects/{PROJECT_ID}/locations/{LOCATION}"
        f"/collections/default_collection/dataStores/{DATA_STORE_ID}"
        f"/branches/default_branch"
    )

    effective_filter = filter_str if filter_str else "*"

    request = discoveryengine.PurgeDocumentsRequest(
        parent=parent,
        filter=effective_filter,
        force=not dry_run,  # force=False → dry run (count only, no delete)
    )

    mode_label = "DRY RUN (no delete)" if dry_run else "LIVE DELETE"
    print(f"\n🗑  Vertex AI Search — Purge Documents [{mode_label}]")
    print(f"   Project    : {PROJECT_ID}")
    print(f"   Data Store : {DATA_STORE_ID}")
    print(f"   Location   : {LOCATION}")
    print(f"   Filter     : '{effective_filter}'")
    print()

    operation = client.purge_documents(request=request)

    print("⏳ Purge operation started — polling for completion...")
    dots = 0
    while not operation.done():
        print(f"   waiting{'.' * (dots % 4 + 1)}")
        dots += 1
        time.sleep(5)

    result = operation.result()

    if dry_run:
        print(f"\n✅ Dry run complete. Would delete: {result.purge_count} document(s).")
    else:
        print(f"\n✅ Purge complete.")
        print(f"   Documents deleted : {result.purge_count}")
        if result.purge_sample:
            print(f"   Sample doc IDs    : {list(result.purge_sample[:5])}")

    print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Purge documents from a Vertex AI Search data store.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Purge everything (clean slate after session)
  python scripts/purge_datastore.py

  # Dry run — see how many docs would be deleted without deleting
  python scripts/purge_datastore.py --dry-run

  # Purge only a specific upload (tagged at import time with upload_id)
  python scripts/purge_datastore.py --filter 'upload_id="abc123"'

  # Use env vars for config
  VERTEX_PROJECT=my-project VERTEX_DATASTORE_ID=my-store python scripts/purge_datastore.py
        """,
    )
    parser.add_argument(
        "--filter",
        default="",
        metavar="EXPR",
        help=(
            "Optional filter expression. "
            "Example: 'upload_id=\"abc123\"'. "
            "Omit to purge ALL documents in the data store."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Count matching documents without actually deleting them.",
    )

    args = parser.parse_args()

    if not args.dry_run:
        confirm = input(
            f"⚠️  This will DELETE documents from data store '{DATA_STORE_ID}'.\n"
            f"   Filter: '{args.filter or '*'}'\n"
            "   Type 'yes' to confirm: "
        )
        if confirm.strip().lower() != "yes":
            print("Aborted.")
            raise SystemExit(0)

    purge_documents(filter_str=args.filter, dry_run=args.dry_run)
