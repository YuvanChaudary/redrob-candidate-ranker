# src/ingestion/candidate_loader.py
"""
Candidate ingestion utilities.
Reads the candidates.jsonl file line-by-line using streaming generators to avoid memory overflow.
"""

import json
import os
from typing import Generator, Dict, Any, Optional

def load_candidates_stream(file_path: str) -> Generator[Dict[str, Any], None, None]:
    """
    Generator that yields candidate profiles from candidates.jsonl line-by-line.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Candidate file not found: {file_path}")
        
    with open(file_path, "r", encoding="utf-8-sig") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                # Log or skip malformed JSON lines
                continue

def load_candidate_by_id(file_path: str, candidate_id: str) -> Optional[Dict[str, Any]]:
    """
    Search and return a candidate dict by candidate_id by streaming the file.
    Returns None if not found.
    """
    for cand in load_candidates_stream(file_path):
        if cand.get("candidate_id") == candidate_id:
            return cand
    return None

def count_candidates(file_path: str) -> int:
    """
    Count total lines/candidates in candidates.jsonl file efficiently.
    """
    if not os.path.exists(file_path):
        return 0
        
    count = 0
    with open(file_path, "r", encoding="utf-8-sig") as f:
        for line in f:
            if line.strip():
                count += 1
    return count
