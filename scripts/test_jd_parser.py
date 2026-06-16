# scripts/test_jd_parser.py
"""
Script to verify and test the Job Description parsing and intelligence extraction logic.
"""

import os
import sys
import json

# Add src to python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from src.jd.jd_loader import load_job_description
from src.jd.jd_profile_builder import JDProfileBuilder

def main():
    jd_path = "raw_data/job_description.txt"
    if not os.path.exists(jd_path):
        print(f"Error: JD file not found at: {jd_path}", file=sys.stderr)
        sys.exit(1)
        
    print(f"Loading Job Description from: {jd_path}")
    jd_text = load_job_description(jd_path)
    
    print("\nRunning JD Profile Builder...")
    builder = JDProfileBuilder()
    profile = builder.build_profile(jd_text)
    
    print("\nParsed JD Profile Structure:")
    print("=" * 50)
    print(json.dumps(profile, indent=2))
    print("=" * 50)
    print("\nVerification Completed successfully.")

if __name__ == "__main__":
    main()
