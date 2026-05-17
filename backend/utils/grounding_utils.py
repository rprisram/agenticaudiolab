from typing import Any, Dict, List, Optional
import os

def extract_grounding_metadata(response: Any) -> Dict[str, Any]:
    """
    Generic utility to extract citations, search entry points, and metadata 
    from a Gemini 3 (google-genai v1) grounded response.
    
    Args:
        response: The LlmResponse object from self.client.models.generate_content(...)
        
    Returns:
        A dictionary containing enriched metadata for traces and UI.
    """
    metadata = {
        "grounded_sources": [],
        "search_entry_point": None,
        "grounding_queries": []
    }
    
    # Check if we have candidates and grounding metadata
    if not hasattr(response, 'candidates') or not response.candidates:
        return metadata
        
    grounding_metadata = getattr(response.candidates[0], 'grounding_metadata', None)
    if not grounding_metadata:
        return metadata

    # 1. Extract Web Sources (Citations)
    if hasattr(grounding_metadata, 'grounding_chunks') and grounding_metadata.grounding_chunks:
        for chunk in grounding_metadata.grounding_chunks:
            if hasattr(chunk, 'web') and chunk.web:
                metadata["grounded_sources"].append({
                    "title": getattr(chunk.web, 'title', 'Unknown Source'),
                    "uri": getattr(chunk.web, 'uri', '#')
                })

    # 2. Extract Search Entry Point (Grounded Search Button HTML)
    sep = getattr(grounding_metadata, 'search_entry_point', None)
    if sep:
        metadata["search_entry_point"] = getattr(sep, 'rendered_content', None)

    # 3. Extract Queries used by Gemini
    metadata["grounding_queries"] = getattr(grounding_metadata, 'retrieval_queries', [])

    return metadata
