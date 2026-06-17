# src/validation/submission_validator.py
"""
Submission Validator Module.
Provides sanity checks to verify that the generated rankings match Redrob format specifications.
"""

import pandas as pd
from typing import List, Set, Tuple, Dict, Any

def validate_submission_format(csv_path: str, valid_candidate_ids: Set[str]) -> Tuple[bool, List[str]]:
    """
    Validates the submission CSV file against the competition rules.
    Returns (is_valid, list_of_errors).
    """
    errors = []
    
    # 1. Read CSV
    try:
        df = pd.read_csv(csv_path)
    except Exception as e:
        errors.append(f"Failed to read submission CSV file: {e}")
        return False, errors
        
    # 2. Check columns
    required_cols = {"candidate_id", "rank", "score", "reasoning"}
    missing_cols = required_cols - set(df.columns)
    if missing_cols:
        errors.append(f"Missing required columns in submission: {missing_cols}")
        return False, errors
        
    # 3. Check row count
    expected_rows = min(100, len(valid_candidate_ids))
    if len(df) != expected_rows:
        errors.append(f"Row count mismatch. Expected exactly {expected_rows} candidates, got {len(df)}")
        
    # 4. Check rank sequence
    ranks = df["rank"].tolist()
    if set(ranks) != set(range(1, expected_rows + 1)):
        errors.append(f"Rank column must contain unique integers from 1 to {expected_rows}.")
        
    # 5. Check unique candidate IDs
    ids = df["candidate_id"].tolist()
    if len(set(ids)) != len(ids):
        errors.append("Duplicate candidate_ids found in submission.")
        
    # 6. Check candidate ID existence in database
    for idx, cid in enumerate(ids):
        if cid not in valid_candidate_ids:
            errors.append(f"Row {idx+1}: Candidate ID '{cid}' does not exist in the candidate database.")
            
    # 7. Check monotonic non-increasing scores
    scores = df["score"].tolist()
    for i in range(len(scores) - 1):
        if scores[i] < scores[i+1]:
            errors.append(f"Score violation: Row {i+1} score ({scores[i]}) is less than Row {i+2} score ({scores[i+1]}). Scores must be non-increasing.")
            break
            
    # 8. Check empty reasoning strings
    reasoning_list = df["reasoning"].fillna("").tolist()
    for idx, reason in enumerate(reasoning_list):
        if not reason.strip():
            errors.append(f"Row {idx+1}: Reasoning string is empty or missing.")
            
    is_valid = len(errors) == 0
    return is_valid, errors
