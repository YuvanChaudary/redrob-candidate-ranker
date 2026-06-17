# scripts/precompute_embeddings.py
"""
This script precomputes semantic embeddings for all candidates in candidates.jsonl.
It concatenates key profile fields and career history descriptions into a single text block,
vectorizes them using the BAAI/bge-large-en-v1.5 model, and saves the output matrix
and mapping files to the data/ directory.

Dependencies:
    sentence-transformers
    numpy
    torch
    tqdm

Usage:
    python scripts/precompute_embeddings.py [path_to_candidates_jsonl]
"""

import os
import sys
import json
import numpy as np
from tqdm import tqdm

# ==============================================================================
# CONFIGURATION CONSTANTS
# ==============================================================================
MODEL_NAME = "BAAI/bge-large-en-v1.5"
BATCH_SIZE = 32  # Optimised batch size for cache efficiency and lower CPU latency
OUTPUT_DIR = "processed_data/embeddings"
EMBEDDINGS_FILE = os.path.join(OUTPUT_DIR, "precomputed_embeddings.npy")
MAPPING_FILE = os.path.join(OUTPUT_DIR, "candidate_id_mapping.json")
METADATA_FILE = os.path.join(OUTPUT_DIR, "embedding_metadata.json")


def find_candidates_file():
    """
    Search for candidates.jsonl in multiple common paths to ensure robust execution
    across different working directories.
    """
    search_paths = [
        "raw_data/candidates.jsonl",
        "raw_data/sample_candidates.jsonl",
        "candidates.jsonl",
        "../candidates.jsonl",
    ]
    for path in search_paths:
        if os.path.exists(path):
            return os.path.abspath(path)
    return None


def extract_candidate_text(cand):
    """
    Extracts and concatenates the text representation for a candidate.
    Concatenates:
      - profile.current_title
      - profile.headline
      - profile.summary
      - career_history[].title
      - career_history[].description
    If the candidate has no career history, falls back to profile.summary.
    """
    profile = cand.get("profile") or {}
    career = cand.get("career_history") or []
    
    current_title = (profile.get("current_title") or "").strip()
    headline = (profile.get("headline") or "").strip()
    summary = (profile.get("summary") or "").strip()
    
    # Extract career history parts (title and description)
    career_texts = []
    if isinstance(career, list):
        for job in career:
            if not isinstance(job, dict):
                continue
            title = (job.get("title") or "").strip()
            desc = (job.get("description") or "").strip()
            job_parts = []
            if title:
                job_parts.append(title)
            if desc:
                job_parts.append(desc)
            if job_parts:
                career_texts.append(" ".join(job_parts))
                
    # Build text representation block
    parts = []
    if current_title:
        parts.append(f"Current Title: {current_title}")
    if headline:
        parts.append(f"Headline: {headline}")
    if summary:
        parts.append(f"Summary: {summary}")
        
    if career_texts:
        parts.append("Career History: " + " ".join(career_texts))
    else:
        # Fallback explicitly if no career history was extracted and summary wasn't added
        if not summary and not parts:
            parts.append(summary)
            
    text = " ".join(parts).strip()
    # Truncate text to 150 words to ensure it fits BGE-large sequence bounds and speeds up CPU inference
    words = text.split()
    if len(words) > 150:
        text = " ".join(words[:150])
    return text


def main():
    # Force UTF-8 stdout and unbuffer output to avoid encoding errors and deadlocks
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)  # type: ignore[union-attr]
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(line_buffering=True)  # type: ignore[union-attr]
    
    # Check if a custom file path was passed via CLI arguments
    if len(sys.argv) > 1:
        candidates_path = os.path.abspath(sys.argv[1])
    else:
        candidates_path = find_candidates_file()
        
    if not candidates_path or not os.path.exists(candidates_path):
        print(f"Error: Candidate file not found. Checked: {candidates_path}", file=sys.stderr)
        sys.exit(1)
        
    print(f"Using candidates file: {candidates_path}")
    
    # Create output directory if it doesn't exist
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # Cache Check
    import hashlib
    global current_hash, hash_path
    try:
        with open(candidates_path, "rb") as f_hash:
            cand_content = f_hash.read()
        current_hash = hashlib.sha256(cand_content).hexdigest()
    except Exception:
        current_hash = None
        
    hash_path = os.path.join(OUTPUT_DIR, "candidate_hash.txt")
    if current_hash and os.path.exists(EMBEDDINGS_FILE) and os.path.exists(MAPPING_FILE) and os.path.exists(hash_path):
        try:
            with open(hash_path, "r", encoding="utf-8") as f_hash:
                cached_hash = f_hash.read().strip()
            if cached_hash == current_hash:
                print("Found matching precomputed candidate embeddings in processed_data/ directory. Skipping CPU vectorization phase...")
                return
        except Exception:
            pass

    # Load heavy frameworks only when caching is missed
    import torch
    import multiprocessing
    from sentence_transformers import SentenceTransformer
    
    num_cores = multiprocessing.cpu_count()
    torch.set_num_threads(max(1, num_cores - 1))
    
    # 1. Device Selection (GPU -> MPS -> CPU)
    if torch.cuda.is_available():
        device = "cuda"
    elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        device = "mps"
    else:
        device = "cpu"
    print(f"Selected device for encoding: {device.upper()}")
    
    # 2. Load the Embedding Model
    print(f"Loading embedding model: {MODEL_NAME}...")
    try:
        model = SentenceTransformer(MODEL_NAME, device=device)
    except Exception as e:
        print(f"Error loading model {MODEL_NAME}: {e}", file=sys.stderr)
        sys.exit(1)
        
    # 3. Stream and Ingest Candidates (Line-by-Line to prevent RAM overflow)
    texts = []
    candidate_ids = []
    skipped_ids = []
    
    total_processed = 0
    total_skipped = 0
    
    # Count total lines for progress bar accuracy
    print("Estimating total lines in candidates file...")
    total_lines = 0
    try:
        with open(candidates_path, "r", encoding="utf-8-sig") as f:
            for _ in f:
                total_lines += 1
    except Exception as e:
        print(f"Error counting lines: {e}. Defaulting progress bar total to 100,000.")
        total_lines = 100000
        
    print(f"Parsing {total_lines} candidates and extracting text...")
    
    with open(candidates_path, "r", encoding="utf-8-sig") as f:
        # Ingestion Progress (periodic print prevents Windows pipe deadlocks)
        for line_idx, line in enumerate(f):
            if line_idx > 0 and line_idx % 20000 == 0:
                print(f"Ingested {line_idx}/{total_lines} candidates...")
            if not line.strip():
                continue
                
            # Parse candidate JSON and handle malformed lines
            try:
                cand = json.loads(line)
            except json.JSONDecodeError as jde:
                print(f"Row {line_idx+1}: skipped due to malformed JSON. Error: {jde}", file=sys.stderr)
                total_skipped += 1
                continue
                
            cid = cand.get("candidate_id")
            if not cid:
                print(f"Row {line_idx+1}: skipped due to missing candidate_id.", file=sys.stderr)
                total_skipped += 1
                continue
                
            # Perform text extraction with robust validation
            try:
                combined_text = extract_candidate_text(cand)
                
                if not combined_text:
                    skipped_ids.append(cid)
                    total_skipped += 1
                    continue
                    
                texts.append(combined_text)
                candidate_ids.append(cid)
                total_processed += 1
                
            except Exception as e:
                print(f"Candidate {cid} (Row {line_idx+1}): skipped due to processing error: {e}", file=sys.stderr)
                skipped_ids.append(cid)
                total_skipped += 1
                continue
                
    print(f"\nSuccessfully extracted text for {total_processed} candidates. Skipped {total_skipped} records.")
    if skipped_ids:
        print(f"Logged {len(skipped_ids)} skipped candidate IDs. Sample: {skipped_ids[:10]}")
        
    print("="*80)
    print("TOTAL CANDIDATES LOADED:", len(candidate_ids))
    print("TOTAL TEXTS LOADED:", len(texts))
    print("="*80)
    
    # 4. Batch Encoding (with torch.no_grad() and normalized embeddings)
    print(f"\nEncoding embeddings in batches of {BATCH_SIZE}...")
    
    with torch.no_grad():
        encoded_batch = model.encode(
            texts,
            batch_size=BATCH_SIZE,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True
        )
        
    # Convert matrix to float32 to reduce disk usage and match specifications
    embeddings_matrix = np.array(encoded_batch, dtype=np.float32)
    
    print("Encoding complete.")
    print("Embeddings Shape:", embeddings_matrix.shape)
    
    # 5. Save Outputs
    print("Saving files...")
    print(f"\nSaving embedding matrix to: {EMBEDDINGS_FILE}")
    np.save(EMBEDDINGS_FILE, embeddings_matrix)
    
    print(f"Saving candidate ID mapping to: {MAPPING_FILE}")
    with open(MAPPING_FILE, "w", encoding="utf-8") as mapping_f:
        json.dump(candidate_ids, mapping_f)
        
    # Write metadata summary
    metadata = {
        "embedding_model_name": MODEL_NAME,
        "embedding_dimension": int(embeddings_matrix.shape[1]),
        "candidate_count": int(embeddings_matrix.shape[0])
    }
    print(f"Saving metadata to: {METADATA_FILE}")
    with open(METADATA_FILE, "w", encoding="utf-8") as meta_f:
        json.dump(metadata, meta_f, indent=2)
        
    # Save the input candidate hash on success
    if current_hash:
        try:
            with open(hash_path, "w", encoding="utf-8") as f_hash:
                f_hash.write(current_hash)
        except Exception:
            pass
        
    # 6. Print Final Statistics
    print("\n" + "="*50)
    print("EMBEDDING PRECOMPUTATION SUMMARY")
    print("="*50)
    print(f"Total Candidates Processed: {total_processed}")
    print(f"Total Candidates Skipped:   {total_skipped}")
    print(f"Embedding Matrix Shape:     {embeddings_matrix.shape}")
    print(f"Embedding Dimension:        {metadata['embedding_dimension']}")
    print(f"Matrix Output File Size:    {os.path.getsize(EMBEDDINGS_FILE) / (1024*1024):.2f} MB")
    print(f"Mapping File Size:          {os.path.getsize(MAPPING_FILE) / 1024:.2f} KB")
    print(f"Metadata File Size:         {os.path.getsize(METADATA_FILE):.2f} bytes")
    print("="*50)
    print("Precomputation completed successfully.")
    print("Finished.")


if __name__ == "__main__":
    main()
