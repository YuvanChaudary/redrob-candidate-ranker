# scripts/build_jd_profile.py
"""
Pipeline script to run the Job Description Intelligence Engine.
Parses job_description.txt, generates data/processed/jd_profile.json,
and saves reports/jd_analysis_report.json.
"""

import os
import sys
import json
import time
from datetime import datetime

# Add src to python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from src.jd.jd_loader import load_job_description
from src.jd.jd_profile_builder import JDProfileBuilder

def main():
    start_time = time.time()
    
    jd_path = "raw_data/job_description.txt"
    out_dir = "data/processed"
    out_path = os.path.join(out_dir, "jd_profile.json")
    report_path = "reports/jd_analysis_report.json"
    
    print("=" * 80)
    print("REDROB JOB DESCRIPTION INTELLIGENCE ENGINE RUN")
    print("=" * 80)
    
    if not os.path.exists(jd_path):
        print(f"Error: Job description file not found at: {jd_path}", file=sys.stderr)
        sys.exit(1)
        
    print(f"Loading job description from: {jd_path}")
    jd_text = load_job_description(jd_path)
    
    print("Initializing JD Profile Builder and parsing text...")
    builder = JDProfileBuilder()
    profile = builder.build_profile(jd_text)
    
    # Ensure target output directory exists
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    
    # Save structured JD profile to JSON
    print(f"Saving structured JD profile to: {out_path}")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2)
        
    # Generate analysis report
    print(f"Generating analysis report at: {report_path}")
    report_data = {
        "required_skill_count": len(profile["required_skills"]),
        "preferred_skill_count": len(profile["preferred_skills"]),
        "negative_signal_count": len(profile["negative_signals"]),
        "target_title_count": len(profile["target_titles"]),
        "target_location_count": len(profile["target_locations"]),
        "behavioral_signal_count": len(profile["behavioral_signals"]),
        "evaluation_signal_count": len(profile["evaluation_signals"]),
        "creation_timestamp": datetime.now().isoformat()
    }
    
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report_data, f, indent=2)
        
    elapsed_time = time.time() - start_time
    
    print("\n" + "=" * 50)
    print("JD INTELLIGENCE ENGINE COMPLETED")
    print("=" * 50)
    print(f"Required Skills Found:  {len(profile['required_skills'])}")
    print(f"Preferred Skills Found: {len(profile['preferred_skills'])}")
    print(f"Negative Signals Found: {len(profile['negative_signals'])}")
    print(f"Target Locations:        {profile['target_locations']}")
    print(f"Experience Bounds:       {profile['experience_range']}")
    print(f"Total Execution Time:   {elapsed_time:.4f} seconds")
    print("=" * 50)
    
    if elapsed_time > 5.0:
        print("Warning: Run execution time exceeded 5 seconds limit.", file=sys.stderr)
        sys.exit(1)
        
    print("Success: Pipeline execution conforms to all constraints.")

if __name__ == "__main__":
    main()
