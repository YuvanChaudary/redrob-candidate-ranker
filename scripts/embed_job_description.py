# scripts/embed_job_description.py
"""
Script to encode the Job Description using the BAAI/bge-large-en-v1.5 model.
Saves the normalized embedding array to data/job_description_embedding.npy.
"""

import os
import sys
import numpy as np

# Add src to python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from src.jd.jd_loader import load_job_description

MODEL_NAME = "BAAI/bge-large-en-v1.5"
JD_PATH = "raw_data/job_description.txt"
OUTPUT_PATH = "data/job_description_embedding.npy"

def main():
    if not os.path.exists(JD_PATH):
        print(f"Error: Job description file not found at {JD_PATH}", file=sys.stderr)
        sys.exit(1)
        
    print(f"Loading Job Description from: {JD_PATH}")
    jd_text = load_job_description(JD_PATH)
    
    import hashlib
    current_hash = hashlib.sha256(jd_text.encode('utf-8')).hexdigest()
    hash_path = "data/job_description_hash.txt"
    
    if os.path.exists(OUTPUT_PATH) and os.path.exists(hash_path):
        try:
            with open(hash_path, "r", encoding="utf-8") as f_hash:
                cached_hash = f_hash.read().strip()
            if cached_hash == current_hash:
                print("Found matching job description embedding in data/ directory. Skipping CPU vectorization phase...")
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
        print(f"Error loading model: {e}", file=sys.stderr)
        sys.exit(1)
        
    # 3. Vectorize Job Description
    print("Encoding job description...")
    with torch.no_grad():
        jd_embedding = model.encode(
            jd_text,
            convert_to_numpy=True,
            normalize_embeddings=True
        )
        
    # Enforce float32 representation
    jd_embedding = np.array(jd_embedding, dtype=np.float32)
    
    # Ensure parent output directory exists
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    
    # Save the embedding
    print(f"Saving job description embedding to: {OUTPUT_PATH}")
    np.save(OUTPUT_PATH, jd_embedding)
    
    with open(hash_path, "w", encoding="utf-8") as f_hash:
        f_hash.write(current_hash)
        
    print(f"Embedding shape: {jd_embedding.shape}")
    print("Job description embedding precomputation completed successfully.")

if __name__ == "__main__":
    main()
