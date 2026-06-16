# scripts/run_ranking.py
"""
Pipeline execution script to run the Phase 5 Intelligent Ranking Engine.
Computes high-fidelity signals and ranks candidates, saving the output Parquet pools,
ranking_debug.jsonl, and reports.

INPUTS:  retrieved_candidates.parquet + candidate_features.parquet (parquet only, no JSONL)
OUTPUTS: ranked_candidates.parquet, top500_candidates.parquet, ranking_debug.jsonl, ranking_report.json
"""

import os
import sys
import json
import time

# Add src to python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from src.ranking.ranking_engine import RankingEngine

def main():
    start_time = time.time()
    
    # Input paths (parquet only — no JSONL re-parsing)
    weights_path = "configs/ranking_weights.yaml"
    retrieved_path = "data/retrieval/retrieved_candidates.parquet"
    features_path = "data/processed/candidate_features.parquet"
        
    # Output paths
    ranking_dir = "data/ranking"
    ranked_out_path = os.path.join(ranking_dir, "ranked_candidates.parquet")
    top500_out_path = os.path.join(ranking_dir, "top500_candidates.parquet")
    debug_out_path = os.path.join(ranking_dir, "ranking_debug.jsonl")
    report_path = "reports/ranking_report.json"
    
    print("=" * 80)
    print("REDROB INTELLIGENT RANKING ENGINE PIPELINE")
    print("=" * 80)
    
    # Check inputs
    required_inputs = [retrieved_path, features_path, weights_path]
    for path in required_inputs:
        if not os.path.exists(path):
            print(f"Error: Required input missing at {path}", file=sys.stderr)
            print("Please run previous pipeline phases first.", file=sys.stderr)
            sys.exit(1)
            
    # Initialize Engine
    print(f"Loading weights config from: {weights_path}")
    engine = RankingEngine(weights_path)
    
    # Run Ranking (no JSONL path needed)
    try:
        ranked_df, diagnostics, debug_records = engine.rank_candidates(
            retrieved_path=retrieved_path,
            features_path=features_path
        )
    except Exception as e:
        print(f"Error executing ranking pipeline: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
        
    # Ensure output directories exist
    os.makedirs(ranking_dir, exist_ok=True)
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    
    # Save Outputs
    print(f"\nSaving full ranked candidate pool to: {ranked_out_path}")
    ranked_df.to_parquet(ranked_out_path, index=False, engine="pyarrow")
    
    # Slice Top 500
    top_k_500 = min(500, len(ranked_df))
    top500_df = ranked_df.head(top_k_500).copy()
    print(f"Saving Top {top_k_500} candidate pool to: {top500_out_path}")
    top500_df.to_parquet(top500_out_path, index=False, engine="pyarrow")
    
    # Save ranking debug log (one JSON per line)
    print(f"Saving ranking debug log to: {debug_out_path}")
    with open(debug_out_path, "w", encoding="utf-8") as f:
        for record in debug_records:
            f.write(json.dumps(record, default=str) + "\n")
    
    # Generate Preview
    preview_cols = ["candidate_id", "final_rank_score", "semantic_similarity", "retrieval_alignment", "production_ml_signal"]
    available_cols = [c for c in preview_cols if c in ranked_df.columns]
    top_50_preview = ranked_df.head(50)[available_cols].to_dict(orient="records")
    
    elapsed_time = time.time() - start_time
    diagnostics["runtime_seconds"] = float(elapsed_time)
    diagnostics["top_50_candidate_preview"] = top_50_preview
    
    print(f"Saving ranking diagnostics report to: {report_path}")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(diagnostics, f, indent=2, default=str)
        
    print("\n" + "=" * 50)
    print("INTELLIGENT RANKING ENGINE COMPLETED")
    print("=" * 50)
    print(f"Total Candidates Ranked:   {diagnostics['candidate_count']}")
    print(f"Top Score:                 {diagnostics['top_score']:.4f}")
    print(f"Median Score:              {diagnostics['median_score']:.4f}")
    print(f"Bottom Score:              {diagnostics['bottom_score']:.4f}")
    print(f"Mean Score:                {diagnostics['mean_score']:.4f}")
    print(f"Score Std Dev:             {diagnostics['score_std']:.4f}")
    print(f"Score Normalization:       {diagnostics.get('score_normalization', 'N/A')}")
    print(f"Debug Records:             {len(debug_records)}")
    print(f"Total Runtime:             {elapsed_time:.4f} seconds")
    print("=" * 50)
    
    if elapsed_time > 60.0:
        print("Warning: Run execution time exceeded 60 seconds limit.", file=sys.stderr)
        sys.exit(1)
        
    print("Success: Intelligent ranking execution complete and compliant.")

if __name__ == "__main__":
    main()
