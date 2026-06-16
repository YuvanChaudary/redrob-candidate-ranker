# scripts/evaluate_local.py
"""
Script to locally evaluate and analyze the generated submission file.
Computes metrics distribution, checks title alignment, company tiering, experience range,
detects presence of honeypot profiles, and writes an evaluation report.
"""

import os
import sys
import json
import pandas as pd
import numpy as np
from datetime import datetime

# Add src to python path
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
# pyrefly: ignore [missing-import]
from src.ingestion.candidate_loader import load_candidates_stream

SUBMISSION_PATH = "outputs/submissions/final_submission.csv"
CANDIDATES_PATH = "raw_data/candidates.jsonl"
HONEYPOT_PATH = "processed_data/features/honeypot_flags.parquet"
REPORT_PATH = "outputs/reports/local_evaluation_report.json"

def main():
    print("=" * 80)
    print("LOCAL SUBMISSION EVALUATOR & ANALYZER")
    print("=" * 80)

    # 1. Check if submission exists
    if not os.path.exists(SUBMISSION_PATH):
        print(f"Error: Submission file not found at {SUBMISSION_PATH}", file=sys.stderr)
        print("Please run rank.py first.", file=sys.stderr)
        sys.exit(1)

    # 2. Check candidates database
    candidates_file = CANDIDATES_PATH
    if not os.path.exists(candidates_file):
        candidates_file = "raw_data/sample_candidates.jsonl"
        print(f"Warning: Main candidates.jsonl not found. Using sample file: {candidates_file}")

    # Load submission
    print(f"Loading submission: {SUBMISSION_PATH}")
    df_sub = pd.read_csv(SUBMISSION_PATH)

    # Load full candidate data for the Top 100 subset to inspect profile properties
    print(f"Loading candidate profile details for the ranked set...")
    ranked_ids = set(df_sub["candidate_id"].astype(str).tolist())
    cand_details = {}
    
    for cand in load_candidates_stream(candidates_file):
        cid = str(cand.get("candidate_id"))
        if cid in ranked_ids:
            cand_details[cid] = cand

    # Load honeypot flags if available
    honeypot_flags: dict[str, bool] = {}
    if os.path.exists(HONEYPOT_PATH):
        print(f"Loading honeypot flags from: {HONEYPOT_PATH}")
        df_hp = pd.read_parquet(HONEYPOT_PATH)
        honeypot_flags = {str(k): bool(v) for k, v in zip(df_hp["candidate_id"], df_hp["is_honeypot"])}
    else:
        print("Warning: Honeypot flags parquet not found. Candidate profile data will be audited on-the-fly.")

    # 3. Compute Metrics
    print("\nAnalyzing Ranker Output Profiles...")
    
    analysis_records = []
    honeypots_in_top_100 = 0
    experience_years_list = []
    tier1_companies_count = 0
    tier2_companies_count = 0
    consulting_companies_count = 0
    missing_details_count = 0

    for idx, row in df_sub.iterrows():
        cid = str(row["candidate_id"])
        score = row["score"]
        rank = row["rank"]
        reasoning = row["reasoning"]
        
        cand = cand_details.get(cid)
        if not cand:
            missing_details_count += 1
            continue
            
        profile = cand.get("profile") or {}
        career = cand.get("career_history") or []
        
        # Experience Years
        yoe = float(profile.get("years_of_experience") or 0.0)
        experience_years_list.append(yoe)
        
        # Company Tier analysis
        current_comp = (profile.get("current_company") or "").lower()
        
        # Check current/past companies
        all_companies = [current_comp]
        for job in career:
            all_companies.append((job.get("company") or "").lower())
            
        is_tier1 = any(any(t1 in c for t1 in ["google", "meta", "amazon", "microsoft", "flipkart", "swiggy", "meesho", "razorpay", "zomato"]) for c in all_companies if c)
        is_consulting = any(any(cons in c for cons in ["tcs", "infosys", "wipro", "capgemini", "cognizant", "accenture"]) for c in all_companies if c)
        
        if is_tier1:
            tier1_companies_count += 1
        if is_consulting:
            consulting_companies_count += 1
            
        # Check honeypot presence
        is_hp = bool(honeypot_flags.get(cid))
        # Fallback inline check if parquet was missing
        if not honeypot_flags:
            # Simple check
            has_expert_zero = False
            for s in cand.get("skills") or []:
                if "expert" in (s.get("proficiency") or "").lower() and s.get("duration_months", 0) == 0:
                    has_expert_zero = True
                    break
            is_hp = has_expert_zero
            
        if is_hp:
            honeypots_in_top_100 += 1
            
        analysis_records.append({
            "rank": int(rank),
            "candidate_id": cid,
            "score": float(score),
            "years_of_experience": yoe,
            "current_title": profile.get("current_title") or "",
            "current_company": profile.get("current_company") or "",
            "is_honeypot": is_hp
        })

    # Summary Statistics
    total_ranked = len(df_sub)
    avg_yoe = np.mean(experience_years_list) if experience_years_list else 0.0
    min_yoe = np.min(experience_years_list) if experience_years_list else 0.0
    max_yoe = np.max(experience_years_list) if experience_years_list else 0.0
    
    score_mean = df_sub["score"].mean()
    score_std = df_sub["score"].std()

    # 4. Display report
    print("\n" + "=" * 50)
    print("EVALUATION METRICS REPORT")
    print("=" * 50)
    print(f"Total Candidates in Submission: {total_ranked}")
    print(f"Average Score:                 {score_mean:.4f} (StdDev: {score_std:.4f})")
    print(f"Years of Experience Range:      {min_yoe:.1f} to {max_yoe:.1f} years (Avg: {avg_yoe:.2f})")
    print(f"Tier-1/Product Firm Candidates: {tier1_companies_count} / {total_ranked}")
    print(f"IT Consulting/Service profiles: {consulting_companies_count} / {total_ranked}")
    print(f"Honeypots in Top 100:           {honeypots_in_top_100} (CRITICAL: Must be 0)")
    print(f"Missing Profile Details in DB:  {missing_details_count}")
    print("=" * 50)

    # 5. Write Report to Disk
    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
    report_data = {
        "timestamp": datetime.now().isoformat(),
        "total_candidates": total_ranked,
        "score_statistics": {
            "mean": float(score_mean),  # type: ignore[arg-type]
            "std": float(score_std),  # type: ignore[arg-type]
            "min": float(df_sub["score"].min()),
            "max": float(df_sub["score"].max())
        },
        "experience_statistics": {
            "mean": float(avg_yoe),
            "min": float(min_yoe),
            "max": float(max_yoe)
        },
        "company_distribution": {
            "tier1_count": tier1_companies_count,
            "consulting_count": consulting_companies_count
        },
        "honeypots_in_top_100": honeypots_in_top_100,
        "is_audited_compliant": honeypots_in_top_100 == 0 and total_ranked == 100,
        "candidate_profiles": analysis_records
    }

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report_data, f, indent=2)
    print(f"Saved evaluation report JSON to: {REPORT_PATH}")
    
    if honeypots_in_top_100 > 0:
        print("\n[CAUTION] Honeypot profiles found in top 100 rankings! Adjust scoring penalties.", file=sys.stderr)
    else:
        print("\n[SUCCESS] No honeypots detected in top 100 rankings. Submissions are clean.")

if __name__ == "__main__":
    main()
