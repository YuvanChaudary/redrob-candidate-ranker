# scripts/run_retrieval.py
"""
Pipeline execution script to run the Semantic Retrieval Engine.
Loads embeddings and features, retrieves the top candidates, and saves the output.
"""

import os
import sys
import json
import time
import argparse
import numpy as np
import pandas as pd

# Add src to python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from src.retrieval.retrieval_engine import RetrievalEngine

def main():
    start_time = time.time()
    
    parser = argparse.ArgumentParser(description="Redrob Semantic Retrieval Engine Pipeline")
    parser.add_argument("--sample", action="store_true", help="Bypass shape verification check for 100-candidate sample files")
    args = parser.parse_args()
    
    # Input paths
    jd_emb_path = "data/job_description_embedding.npy"
    cand_emb_path = "data/precomputed_embeddings.npy"
    mapping_path = "data/candidate_id_mapping.json"
    features_path = "data/processed/candidate_features.parquet"
    jd_profile_path = "data/processed/jd_profile.json"
    
    # Output paths
    retrieved_dir = "data/retrieval"
    top5000_out_path = os.path.join(retrieved_dir, "top5000_candidates.parquet")
    retrieved_out_path = os.path.join(retrieved_dir, "retrieved_candidates.parquet")
    report_path = "reports/retrieval_report.json"
    
    print("=" * 80)
    print("REDROB SEMANTIC RETRIEVAL ENGINE PIPELINE")
    print("=" * 80)
    
    # Check inputs
    required_inputs = [jd_emb_path, cand_emb_path, mapping_path, features_path, jd_profile_path]
    for path in required_inputs:
        if not os.path.exists(path):
            print(f"Error: Required input missing at {path}", file=sys.stderr)
            print("Please run previous pipeline phases first.", file=sys.stderr)
            sys.exit(1)
            
    # Load inputs
    print("Loading Job Description embedding and profile...")
    jd_embedding = np.load(jd_emb_path)
    with open(jd_profile_path, "r", encoding="utf-8") as f:
        jd_profile = json.load(f)
        
    print("Loading candidate embeddings and ID mapping...")
    candidate_embeddings = np.load(cand_emb_path, mmap_mode="r")
    with open(mapping_path, "r", encoding="utf-8") as f:
        candidate_ids = json.load(f)
        
    print("Loading candidate feature store Parquet...")
    features_df = pd.read_parquet(features_path)
    
    # --- Verification Gate (Adjustment 1) ---
    print("Executing verification gate on embeddings...")
    if not args.sample:
        # Enforce full 100k candidate bounds
        assert candidate_embeddings.shape[0] >= 100000, f"Error: Candidate embeddings shape {candidate_embeddings.shape[0]} is too small for production run. Did you run precomputation on sample candidates by mistake? Use --sample flag to test."
        
    assert candidate_embeddings.shape[1] == 1024, f"Error: Candidate embeddings shape[1] is {candidate_embeddings.shape[1]}, expected 1024."
    assert jd_embedding.shape[0] == 1024, f"Error: JD embedding shape[0] is {jd_embedding.shape[0]}, expected 1024."

    # Load complete embeddings in memory for matrix multiplication
    cand_embeddings_data = np.load(cand_emb_path)
    
    # 2. Execute Retrieval
    print("\nRunning Retrieval Engine...")
    engine = RetrievalEngine(jd_profile)
    top5000_df, retrieved_df, report_stats = engine.retrieve_candidates(
        jd_embedding=jd_embedding,
        candidate_embeddings=cand_embeddings_data,
        candidate_ids=candidate_ids,
        features_df=features_df
    )
    
    # Ensure output folders exist
    os.makedirs(retrieved_dir, exist_ok=True)
    
    # Save outputs
    print(f"\nSaving recalled Top 5000 pool to: {top5000_out_path}")
    top5000_df.to_parquet(top5000_out_path, index=False, engine="pyarrow")
    
    print(f"Saving retrieved Top 2000 pool to: {retrieved_out_path}")
    retrieved_df.to_parquet(retrieved_out_path, index=False, engine="pyarrow")
    
    elapsed_time = time.time() - start_time
    report_stats["retrieval_runtime_seconds"] = float(elapsed_time)  # type: ignore[arg-type]
    
    print(f"Saving retrieval report to: {report_path}")
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report_stats, f, indent=2)
        
    print("\n" + "=" * 50)
    print("SEMANTIC RETRIEVAL ENGINE COMPLETED")
    print("=" * 50)
    print(f"Total Database Candidates:  {report_stats['candidate_count']}")
    print(f"Recalled Top-5000 Size:     {len(top5000_df)}")
    print(f"Top-5000 Cosine Cutoff:     {report_stats['top5000_cutoff']:.4f}")
    print(f"Retrieved Top-2000 Size:    {report_stats['retrieved_candidates']}")
    print(f"Total Execution Time:       {elapsed_time:.4f} seconds")
    print("=" * 50)
    
    if elapsed_time > 300.0:
        print("Warning: Run execution time exceeded 5 minutes limit.", file=sys.stderr)
        sys.exit(1)
        
    print("Success: Retrieval execution complete and compliant.")

if __name__ == "__main__":
    main()
