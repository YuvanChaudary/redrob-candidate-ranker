# scripts/build_feature_store.py
"""
Pipeline script to extract intelligence features from candidate profiles
and build the production-grade Feature Store.
"""

import os
import sys
import json
import argparse
import pandas as pd
import numpy as np
from datetime import datetime
from tqdm import tqdm

# Add src to python path
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from src.ingestion.candidate_loader import load_candidates_stream, count_candidates
from src.features.feature_builder import FeatureBuilder

def main():
    parser = argparse.ArgumentParser(description="Redrob Candidate Feature Store Builder")
    parser.add_argument("--candidates", type=str, default="raw_data/candidates.jsonl", help="Path to candidates.jsonl")
    parser.add_argument("--out-dir", type=str, default="data/processed", help="Output directory for features and metadata")
    parser.add_argument("--report", type=str, default="reports/feature_store_report.json", help="Path to save validation report")
    args = parser.parse_args()

    # Fallback to sample file if main file is missing
    candidates_file = args.candidates
    if not os.path.exists(candidates_file):
        candidates_file = "raw_data/sample_candidates.jsonl"
        print(f"Warning: Specified candidates file not found. Falling back to: {candidates_file}")

    if not os.path.exists(candidates_file):
        print(f"Error: Candidate file not found at {candidates_file}", file=sys.stderr)
        sys.exit(1)

    print("=" * 80)
    print("REDROB CANDIDATE INTELLIGENCE FEATURE STORE BUILDER")
    print("=" * 80)
    print(f"Ingesting: {candidates_file}")
    
    # 1. Initialize Builder
    builder = FeatureBuilder()
    
    # Estimate total records
    print("Counting total candidates...")
    total_records = count_candidates(candidates_file)
    print(f"Total candidates to process: {total_records}")
    
    # 2. Ingest and Extract Features in Memory-Safe Batches
    features_list = []
    
    # Process line-by-line (periodic print prevents Windows pipe deadlocks)
    for line_idx, cand in enumerate(load_candidates_stream(candidates_file)):
        if line_idx > 0 and line_idx % 20000 == 0:
            print(f"Processed {line_idx}/{total_records} candidates features...")
        feat = builder.build_features(cand)
        features_list.append(feat)
        
    print("\nConverting features to pandas DataFrame...")
    df = pd.DataFrame(features_list)
    
    # 3. Enforce Schema and Types for Compression & Performance
    print("Enforcing column types and optimizing memory...")
    # Convert string columns
    str_cols = ["candidate_id", "current_title", "current_company", "location", "title_category", "company_type"]
    for col in str_cols:
        if col in df.columns:
            df[col] = df[col].astype(str).fillna("")
            
    # Convert bool columns
    bool_cols = [c for c in df.columns if c.startswith("has_") or c.startswith("is_") or c.endswith("_flag")]
    for col in bool_cols:
        if col in df.columns:
            df[col] = df[col].astype(bool)
            
    # Convert float columns
    float_cols = [
        "years_of_experience", "product_company_score", "service_company_score", "startup_score",
        "average_tenure_months", "career_span_years", "notice_score", "response_rate",
        "activity_score", "engagement_score", "job_seeking_score", "honeypot_score", "skill_inflation_score"
    ]
    for col in float_cols:
        if col in df.columns:
            df[col] = df[col].astype(np.float32).fillna(0.0)
            
    # Convert int columns
    int_cols = [
        "notice_period_days", "title_seniority_score", "job_count", "promotion_count",
        "distinct_companies", "startup_experience_count", "product_company_count", "service_company_count",
        "career_anomaly_count"
    ]
    for col in int_cols:
        if col in df.columns:
            df[col] = df[col].astype(np.int32).fillna(0)

    # 4. Save Parquet Feature Store
    os.makedirs(args.out_dir, exist_ok=True)
    parquet_out = os.path.join(args.out_dir, "candidate_features.parquet")
    print(f"Saving feature store Parquet to: {parquet_out}")
    df.to_parquet(parquet_out, index=False, engine="pyarrow", compression="snappy")
    
    # 5. Save Feature Store Metadata
    metadata_out = os.path.join(args.out_dir, "candidate_features_metadata.json")
    print(f"Saving metadata JSON to: {metadata_out}")
    
    metadata = {
        "row_count": int(df.shape[0]),  # type: ignore[arg-type]
        "column_count": int(df.shape[1]),  # type: ignore[arg-type]
        "feature_names": list(df.columns),
        "creation_timestamp": datetime.now().isoformat(),
        "dataset_version": "1.0.0"
    }
    
    with open(metadata_out, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
        
    # 6. Generate Validation Report
    report_path = args.report
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    print(f"Generating validation report at: {report_path}")
    
    # Compute distributions
    title_dist = df["title_category"].value_counts().to_dict()
    company_dist = df["company_type"].value_counts().to_dict()
    
    location_dist = {
        "is_bangalore": int(df["is_bangalore"].sum()),
        "is_pune": int(df["is_pune"].sum()),
        "is_noida": int(df["is_noida"].sum()),
        "is_delhi_ncr": int(df["is_delhi_ncr"].sum()),
        "is_hyderabad": int(df["is_hyderabad"].sum()),
        "is_mumbai": int(df["is_mumbai"].sum()),
        "is_tier1_city": int(df["is_tier1_city"].sum()),
        "is_india": int(df["is_india"].sum()),
        "needs_relocation": int(df["needs_relocation"].sum())
    }
    
    hp_stats = {
        "total_anomalies_detected": int((df["career_anomaly_count"] > 0).sum()),  # type: ignore[arg-type]
        "average_honeypot_score": float(df["honeypot_score"].mean()),  # type: ignore[arg-type]
        "max_honeypot_score": float(df["honeypot_score"].max()),
        "overlapping_roles_count": int(df["overlapping_roles_flag"].sum()),  # type: ignore[arg-type]
        "expert_zero_months_count": int((df["skill_inflation_score"] > 0).sum())  # type: ignore[arg-type]
    }
    
    missing_summary = df.isnull().sum().to_dict()
    # Normalize values for output
    missing_summary = {k: int(v) for k, v in missing_summary.items() if v > 0}
    
    report_data = {
        "candidate_count": int(df.shape[0]),  # type: ignore[arg-type]
        "feature_count": int(df.shape[1]),  # type: ignore[arg-type]
        "missing_value_summary": missing_summary,
        "title_distribution": title_dist,
        "company_distribution": company_dist,
        "location_distribution": location_dist,
        "honeypot_statistics": hp_stats,
        "creation_timestamp": datetime.now().isoformat()
    }
    
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report_data, f, indent=2)
        
    print("\n" + "=" * 50)
    print("FEATURE STORE GENERATION COMPLETED")
    print("=" * 50)
    print(f"Total Rows:     {df.shape[0]}")
    print(f"Total Columns:  {df.shape[1]}")
    print(f"Parquet Size:   {os.path.getsize(parquet_out) / (1024*1024):.2f} MB")
    print("=" * 50)

if __name__ == "__main__":
    main()
