# scripts/detect_honeypots.py
"""
Script to scan the candidate database for synthetic logical traps (honeypots).
Outputs boolean flags for each candidate to honeypot_flags.parquet.
"""

import os
import sys
import json
import pandas as pd
import numpy as np
from datetime import datetime
from tqdm import tqdm

# Add src to python path
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from src.ingestion.candidate_loader import load_candidates_stream

OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "processed_data", "features", "honeypot_flags.parquet")

def analyze_candidate_honeypots(cand: dict) -> dict:
    profile = cand.get("profile") or {}
    career = cand.get("career_history") or []
    skills = cand.get("skills") or []
    cid = cand.get("candidate_id")
    
    # Check 1: Chronology violation (end_date < start_date)
    chronology_violation = False
    current_jobs_count = 0
    summed_duration_months = 0
    
    for job in career:
        if not isinstance(job, dict):
            continue
        
        # Count role duration
        dur = job.get("duration_months") or 0
        summed_duration_months += dur
        
        if job.get("is_current"):
            current_jobs_count += 1
            
        start = job.get("start_date")
        end = job.get("end_date")
        if start and end:
            try:
                s_dt = datetime.strptime(start, "%Y-%m-%d")
                e_dt = datetime.strptime(end, "%Y-%m-%d")
                if e_dt < s_dt:
                    chronology_violation = True
            except ValueError:
                pass
                
    # Check 2: Multiple current jobs
    multiple_current_jobs = current_jobs_count > 1
    
    # Check 3: Expert Zero Months Skills
    # Look for skills marked as "expert" but with 0 duration_months
    expert_zero_months = False
    for skill in skills:
        if not isinstance(skill, dict):
            continue
        proficiency = (skill.get("proficiency") or "").lower()
        duration = skill.get("duration_months") or 0
        if "expert" in proficiency and duration == 0:
            expert_zero_months = True
            break
            
    # Check 4: Years of experience mismatch
    yoe_inconsistency = False
    profile_yoe = profile.get("years_of_experience") or 0.0
    summed_yoe = summed_duration_months / 12.0
    if profile_yoe > 0:
        deviation = abs(summed_yoe - profile_yoe)
        if deviation > (0.50 * profile_yoe):
            yoe_inconsistency = True
    elif summed_yoe > 0.5:
        # Profile claims 0 years, but has job history representing >6 months
        yoe_inconsistency = True
        
    # Is honeypot if ANY of the checks are triggered
    is_honeypot = chronology_violation or multiple_current_jobs or expert_zero_months or yoe_inconsistency
    
    return {
        "candidate_id": cid,
        "is_honeypot": bool(is_honeypot),
        "chronology_violation": bool(chronology_violation),
        "multiple_current_jobs": bool(multiple_current_jobs),
        "expert_zero_months": bool(expert_zero_months),
        "yoe_inconsistency": bool(yoe_inconsistency)
    }

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Redrob Candidate Honeypot Detector")
    parser.add_argument("--candidates", type=str, default="raw_data/candidates.jsonl", help="Path to candidates.jsonl")
    args = parser.parse_args()
    
    candidates_path = args.candidates
    if not os.path.exists(candidates_path):
        candidates_path = "raw_data/sample_candidates.jsonl"
        print(f"Warning: Specified candidates file not found. Falling back to: {candidates_path}")
        
    print(f"Scanning for honeypot traps in: {candidates_path}")
    
    records = []
    
    # Stream and detect honeypots
    for cand in tqdm(load_candidates_stream(candidates_path), desc="Honeypot Audit"):
        res = analyze_candidate_honeypots(cand)
        records.append(res)
        
    df = pd.DataFrame(records)
    
    # Enforce data types
    df["candidate_id"] = df["candidate_id"].astype(str)
    df["is_honeypot"] = df["is_honeypot"].astype(bool)
    df["chronology_violation"] = df["chronology_violation"].astype(bool)
    df["multiple_current_jobs"] = df["multiple_current_jobs"].astype(bool)
    df["expert_zero_months"] = df["expert_zero_months"].astype(bool)
    df["yoe_inconsistency"] = df["yoe_inconsistency"].astype(bool)
    
    # Make parent output directory
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    
    # Save the output Parquet file
    print(f"Saving honeypot flags to: {OUTPUT_PATH}")
    df.to_parquet(OUTPUT_PATH, index=False, engine="pyarrow")
    
    # Print summary statistics
    total = len(df)
    honeypots = df["is_honeypot"].sum()
    print("\n" + "="*50)
    print("HONEYPOT AUDIT SUMMARY")
    print("="*50)
    print(f"Total Candidates Audited:      {total}")
    print(f"Honeypots Detected:            {honeypots} ({honeypots/total*100:.2f}%)")
    print(f" - Chronology Violations:      {df['chronology_violation'].sum()}")
    print(f" - Multiple Current Jobs:      {df['multiple_current_jobs'].sum()}")
    print(f" - Expert Zero-Months Skills:  {df['expert_zero_months'].sum()}")
    print(f" - Experience Inconsistencies: {df['yoe_inconsistency'].sum()}")
    print("="*50)
    print("Honeypot detection completed successfully.")

if __name__ == "__main__":
    main()
