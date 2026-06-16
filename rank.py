# rank.py
"""
Main entrypoint script for the Redrob candidate discovery and ranking pipeline.
Stitches retrieval, filtering, scoring, reasoning, and validation together.
"""

import os
import sys
import argparse
import json
import yaml
import numpy as np
import pandas as pd
from datetime import datetime
from typing import List, Dict, Any, Set

# Add src to python path
sys.path.append(os.path.join(os.path.dirname(__file__)))

from src.ingestion.candidate_loader import load_candidates_stream, count_candidates
from src.ingestion.jd_loader import load_job_description
from src.retrieval.semantic_retriever import load_embeddings, load_candidate_mapping, retrieve_top_k
from src.ranking.stage1_filters import (
    filter_marketing_candidates,
    filter_consulting_only_profiles,
    filter_experience_outliers,
    filter_cv_only_profiles
)
from src.ranking.final_ranker import compute_final_score, rank_candidates
from src.reasoning.reasoning_generator import generate_reasoning
from src.validation.submission_validator import validate_submission_format
from src.submission.submission_builder import enforce_reasoning_constraints

# Load YAML utility
def load_yaml(path: str) -> dict:
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}

def main():
    parser = argparse.ArgumentParser(description="Redrob Candidate Discovery & Ranking Pipeline")
    parser.add_argument("--candidates", type=str, default="raw_data/candidates.jsonl", help="Path to candidates.jsonl")
    parser.add_argument("--jd", type=str, default="raw_data/job_description.txt", help="Path to job_description.txt")
    parser.add_argument("--embeddings", type=str, default="processed_data/embeddings/precomputed_embeddings.npy", help="Path to precomputed embeddings matrix")
    parser.add_argument("--mapping", type=str, default="processed_data/embeddings/candidate_id_mapping.json", help="Path to candidate mapping json")
    parser.add_argument("--jd_emb", type=str, default="processed_data/jd/jd_embedding.npy", help="Path to precomputed JD embedding")
    parser.add_argument("--out", type=str, default="outputs/submissions/final_submission.csv", help="Path to save output CSV")
    args = parser.parse_args()
    
    current_date = datetime(2026, 6, 15)
    print("="*80)
    print("REDROB AI CANDIDATE RANKING ENGINE RUN")
    print("="*80)
    
    # 1. Load Configurations
    scoring_cfg = load_yaml("configs/scoring_config.yaml")
    company_cfg = load_yaml("configs/company_weights.yaml")
    location_cfg = load_yaml("configs/location_weights.yaml")
    
    consulting_firms = company_cfg.get("consulting_service_firms") or []
    
    # 2. Load Job Description
    print(f"Loading Job Description: {args.jd}")
    jd_text = load_job_description(args.jd)
    
    # 3. Retrieve Candidate ID subset via Semantic Search (if embeddings are precomputed)
    retrieved_candidates = None
    semantic_scores = {}
    
    if os.path.exists(args.embeddings) and os.path.exists(args.mapping):
        print("Precomputed candidate embeddings located. Executing fast semantic search retrieval...")
        try:
            embeddings_matrix = load_embeddings(args.embeddings)
            candidate_mapping = load_candidate_mapping(args.mapping)
            
            # Load or encode JD
            if os.path.exists(args.jd_emb):
                print(f"Loading precomputed JD embedding from: {args.jd_emb}")
                jd_embedding = np.load(args.jd_emb)
            else:
                print("No precomputed JD embedding. Vectorizing on-the-fly...")
                # pyrefly: ignore [missing-import]
                from sentence_transformers import SentenceTransformer
                # pyrefly: ignore [missing-import]
                import torch
                device = "cuda" if torch.cuda.is_available() else "cpu"
                model = SentenceTransformer("BAAI/bge-large-en-v1.5", device=device)
                with torch.no_grad():
                    jd_embedding = model.encode(jd_text, convert_to_numpy=True, normalize_embeddings=True)
                    
            # Retrieve top 1000 candidates semantically
            retrieval_results = retrieve_top_k(jd_embedding, embeddings_matrix, candidate_mapping, top_k=1000)
            retrieved_candidates = {cid for cid, _ in retrieval_results}
            semantic_scores = {cid: score for cid, score in retrieval_results}
            print(f"Successfully retrieved Top {len(retrieved_candidates)} candidate IDs.")
        except Exception as e:
            print(f"Warning: Semantic retrieval failed ({e}). Falling back to full database scan.", file=sys.stderr)
    else:
        print("No precomputed candidate embeddings found. Falling back to full database scan.")
        
    # 4. Stream candidates and apply filters & scoring
    scored_candidates = []
    
    total_candidates = count_candidates(args.candidates)
    print(f"Streaming and processing candidate database ({total_candidates} records)...")
    
    processed_count = 0
    filtered_marketing = 0
    filtered_consulting = 0
    filtered_yoe = 0
    filtered_empty = 0
    passed_validation = 0
    
    # Track all candidate IDs seen for validation
    all_valid_candidate_ids = set()
    
    for cand in load_candidates_stream(args.candidates):
        cid = cand.get("candidate_id")
        if not cid:
            continue
            
        all_valid_candidate_ids.add(cid)
        processed_count += 1
        
        # If semantic retrieval is enabled, skip candidates not in retrieved set
        if retrieved_candidates is not None and cid not in retrieved_candidates:
            continue
            
        is_filtered = False
        
        # --- Stage 1 Filtering ---
        # A. Filter Marketing Boilerplate Trap
        if filter_marketing_candidates(cand):
            filtered_marketing += 1
            is_filtered = True
            
        # B. Filter Consulting Service-Only History
        elif filter_consulting_only_profiles(cand, consulting_firms):
            filtered_consulting += 1
            is_filtered = True
            
        # C. Filter Timeline/Experience Anomalies (logical traps)
        elif filter_experience_outliers(cand):
            filtered_yoe += 1
            is_filtered = True
            
        # D. Filter Empty Profiles
        elif filter_cv_only_profiles(cand):
            filtered_empty += 1
            is_filtered = True
            
        if not is_filtered:
            passed_validation += 1
            
        # --- Scoring ---
        sem_sim = semantic_scores.get(cid, 0.5)  # Default average similarity if not retrieved
        score_details = compute_final_score(cand, sem_sim, scoring_cfg, company_cfg, location_cfg, current_date)
        
        final_score = score_details["final_score"]
        if is_filtered:
            final_score -= 1000.0
            
        # Generate Factual Reasoning
        reasoning_text = generate_reasoning(cand)
        
        scored_candidates.append({
            "candidate_id": cid,
            "score": final_score,
            "final_score": final_score,
            "reasoning": reasoning_text,
            "raw_record": cand
        })
        
    print(f"\nProcessing Statistics:")
    print(f" - Total database candidates:        {total_candidates}")
    print(f" - Scanned candidates:               {processed_count}")
    print(f" - Discarded marketing traps:        {filtered_marketing}")
    print(f" - Discarded IT consulting only:     {filtered_consulting}")
    print(f" - Discarded chronology/YoE traps:   {filtered_yoe}")
    print(f" - Discarded empty profiles:         {filtered_empty}")
    print(f" - Passed Stage 1 filters:           {passed_validation}")
    print(f" - Scored candidates:                {len(scored_candidates)}")
    
    # 5. Final Ranking and Selection (Top 100)
    final_rankings = rank_candidates(scored_candidates)
    # Filter out candidates with negative scores (who failed Stage 1 filters)
    valid_rankings = [c for c in final_rankings if c["score"] >= 0.0]
    
    # If the number of valid rankings is less than 100, pad the remaining slots
    # with the highest-scoring filtered candidates to ensure we output exactly 100 rows (required by validate_submission.py)
    if len(valid_rankings) < 100:
        filtered_rankings = [c for c in final_rankings if c["score"] < 0.0]
        pad_size = min(100 - len(valid_rankings), len(filtered_rankings))
        valid_rankings.extend(filtered_rankings[:pad_size])
        
    top_100 = valid_rankings[:100]
    
    # Build Output DataFrame
    output_records = []
    for idx, c in enumerate(top_100):
        # Enforce strict reasoning constraints (<= 2 sentences, <= 50 words)
        clean_reasoning = enforce_reasoning_constraints(c["reasoning"])
        output_records.append({
            "candidate_id": c["candidate_id"],
            "rank": idx + 1,
            "score": round(c["score"], 4),
            "reasoning": clean_reasoning
        })
        
    df_out = pd.DataFrame(output_records)
    
    # Make sure target output directory exists
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    
    # Write submission CSV
    print(f"\nWriting submission CSV to: {args.out}")
    df_out.to_csv(args.out, index=False, encoding="utf-8", lineterminator="\n")
    
    # 6. Submission Validation
    print("Validating submission format compliance...")
    is_valid, validation_errors = validate_submission_format(args.out, all_valid_candidate_ids)
    
    if is_valid:
        print("Success: Submission format is 100% compliant with Redrob specifications!")
    else:
        print("Warning: Submission format validation failed! Errors detected:", file=sys.stderr)
        for err in validation_errors:
            print(f" - {err}", file=sys.stderr)
            
    print("="*80)
    print("PIPELINE EXECUTION COMPLETE")
    print("="*80)

if __name__ == "__main__":
    main()
