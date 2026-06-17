# src/submission/submission_schema_validator.py
"""
Submission Schema Validator Module.
Sanity checks final submission DataFrame to guarantee that it conforms to all
competition formatting and monotonicity constraints.
"""

from typing import Tuple, List
import pandas as pd


def validate_submission_df(df: pd.DataFrame) -> Tuple[bool, List[str]]:
    """
    Validates the generated submission DataFrame.
    
    Args:
        df: Prepared submission DataFrame.
        
    Returns:
        Tuple of (is_valid, list of errors).
    """
    errors = []
    
    # Check total candidates to determine expected row count
    import os
    expected_rows = 100
    
    # Try ranked_candidates.parquet first
    ranked_path = "data/ranking/ranked_candidates.parquet"
    if os.path.exists(ranked_path):
        try:
            full_ranked_df = pd.read_parquet(ranked_path)
            expected_rows = min(100, len(full_ranked_df))
        except:
            pass
    else:
        # Try candidate_features.parquet
        features_path = "data/processed/candidate_features.parquet"
        if os.path.exists(features_path):
            try:
                full_features_df = pd.read_parquet(features_path)
                expected_rows = min(100, len(full_features_df))
            except:
                pass
    
    # 1. Row count validation
    if len(df) != expected_rows:
        errors.append(f"Row count mismatch: expected exactly {expected_rows} rows, got {len(df)}")
        
    # 2. Exactly 4 columns
    expected_cols = ["candidate_id", "rank", "score", "reasoning"]
    if list(df.columns) != expected_cols:
        errors.append(f"Column mismatch: expected {expected_cols}, got {list(df.columns)}")
        
    # 3. No null values
    null_cols = df.columns[df.isnull().any()].tolist()
    if null_cols:
        errors.append(f"Null values detected in columns: {null_cols}")
        
    # 4. Scores in [0, 1]
    if "score" in df.columns:
        scores = df["score"].tolist()
        for i, val in enumerate(scores):
            if not (0.0 <= val <= 1.0):
                errors.append(f"Score bounds violation: Row {i+1} score {val} is outside [0, 1]")
                
        # 5. Rank Monotonicity Validation: score[i] >= score[i+1] for all i
        for i in range(len(scores) - 1):
            if scores[i] < scores[i+1]:
                errors.append(
                    f"Score monotonicity violation: Row {i+1} score ({scores[i]}) is less than Row {i+2} score ({scores[i+1]}). "
                    "Scores must be non-increasing."
                )
                
    # 6. Ranks are unique integers 1-expected_rows
    if "rank" in df.columns:
        ranks = df["rank"].tolist()
        if ranks != list(range(1, expected_rows + 1)):
            errors.append(f"Rank sequence mismatch: ranks must be exactly 1 to {expected_rows} sequentially")
            
    # 7. Reasoning length constraints (max 2 sentences and max 50 words)
    if "reasoning" in df.columns:
        reasoning_list = df["reasoning"].tolist()
        for idx, reason in enumerate(reasoning_list):
            if not isinstance(reason, str) or not reason.strip():
                errors.append(f"Row {idx+1}: Reasoning is empty or not a string")
                continue
                
            # Sentence count check
            sentences = [s.strip() for s in reason.split(".") if s.strip()]
            if len(sentences) > 2:
                errors.append(f"Row {idx+1}: Reasoning has {len(sentences)} sentences, exceeds maximum of 2")
                
            # Word count check
            words = reason.split()
            if len(words) > 50:
                errors.append(f"Row {idx+1}: Reasoning has {len(words)} words, exceeds maximum of 50")
                
    is_valid = len(errors) == 0
    return is_valid, errors
