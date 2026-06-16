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
    
    # 1. Exactly 100 rows
    if len(df) != 100:
        errors.append(f"Row count mismatch: expected exactly 100 rows, got {len(df)}")
        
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
                
        # 5. Rank Monotonicity Validation: score[i] >= score[i+1] for all i in [0..98]
        for i in range(len(scores) - 1):
            if scores[i] < scores[i+1]:
                errors.append(
                    f"Score monotonicity violation: Row {i+1} score ({scores[i]}) is less than Row {i+2} score ({scores[i+1]}). "
                    "Scores must be non-increasing."
                )
                
    # 6. Ranks are unique integers 1-100
    if "rank" in df.columns:
        ranks = df["rank"].tolist()
        if ranks != list(range(1, 101)):
            errors.append("Rank sequence mismatch: ranks must be exactly 1 to 100 sequentially")
            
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
