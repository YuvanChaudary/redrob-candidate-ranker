# src/ingestion/jd_loader.py
"""
Job Description ingestion utilities.
Reads the job description text file.
"""

import os

def load_job_description(file_path: str) -> str:
    """
    Read and return the text contents of the Job Description file.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Job description file not found: {file_path}")
        
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read().strip()
