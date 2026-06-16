# src/submission/submission_builder.py
"""
Submission Builder Module.
Loads ranking and reasoning outputs, applies formatting and stability constraints,
and outputs a clean candidate pool sliced to the top 100.
"""

import json
import numpy as np
import pandas as pd
from typing import Dict, Any, Optional, cast


import re

def enforce_reasoning_constraints(text: str) -> str:
    """
    Enforces reasoning length to ensure it is max 2 sentences AND max 50 words
    (whichever is stricter).
    """
    if not isinstance(text, str) or not text.strip():
        return "Candidate ranked based on semantic similarity and JD alignment signals."
    
    # 1. Enforce max 2 sentences using regex that preserves punctuation and ignores decimals
    parts = re.split(r'([.!?])(?=\s|$)', text)
    raw_sentences = []
    for i in range(0, len(parts) - 1, 2):
        sentence = parts[i].strip() + parts[i+1]
        if sentence:
            raw_sentences.append(sentence)
    if len(parts) % 2 != 0 and parts[-1].strip():
        raw_sentences.append(parts[-1].strip())
        
    sentences = raw_sentences[:2]
    
    reconstructed = " ".join(sentences)
    if not reconstructed.endswith((".", "!", "?")):
        reconstructed += "."
        
    # 2. Enforce max 50 words
    words = reconstructed.split()
    if len(words) > 50:
        words = words[:50]
        reconstructed = " ".join(words)
        # Ensure it has a trailing punctuation
        if not reconstructed.endswith((".", "!", "?")):
            reconstructed = reconstructed.rstrip(",:;! ")
            reconstructed += "."
            
    return reconstructed


class SubmissionBuilder:
    def __init__(self, seed: int = 42):
        self.seed = seed
        np.random.seed(seed)

    def build_submission(self, ranking_path: str, reasoning_path: str) -> pd.DataFrame:
        """
        Builds the final submission DataFrame.
        """
        # Load Parquet
        ranking_df = pd.read_parquet(ranking_path)
        
        # Load JSONL reasoning
        reasoning_records = []
        with open(reasoning_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    reasoning_records.append(json.loads(line))
        reasoning_df = pd.DataFrame(reasoning_records)
        
        # Select relevant columns for join
        if "final_rank_score" in ranking_df.columns:
            ranking_cols = ["candidate_id", "final_rank_score"]
        else:
            ranking_cols = ["candidate_id", "score"]
            
        ranking_df_subset = cast(pd.DataFrame, ranking_df[ranking_cols].copy())
        ranking_df_subset.columns = ["candidate_id", "score"]
        
        reasoning_df_subset = cast(
            pd.DataFrame,
            reasoning_df[["candidate_id", "final_summary"]].copy()
            if "final_summary" in reasoning_df.columns
            else reasoning_df[["candidate_id", "reasoning"]].copy()
        )
        reasoning_df_subset.columns = ["candidate_id", "reasoning"]
        
        # Cast candidate_ids to string BEFORE merge to ensure stable joining
        ranking_df_subset["candidate_id"] = ranking_df_subset["candidate_id"].astype(str)
        reasoning_df_subset["candidate_id"] = reasoning_df_subset["candidate_id"].astype(str)
        
        # Perform join
        merged_df = ranking_df_subset.merge(reasoning_df_subset, on="candidate_id", how="left")
        
        # Handle missing reasoning
        merged_df["reasoning"] = merged_df["reasoning"].fillna("Candidate ranked based on semantic similarity and JD alignment signals.")
        merged_df["reasoning"] = merged_df["reasoning"].apply(enforce_reasoning_constraints)
        
        # Cast candidate_id to string BEFORE sorting
        merged_df["candidate_id"] = merged_df["candidate_id"].astype(str)
        
        # Round scores to exactly 6 decimals to prevent floating-point drift
        merged_df["score"] = merged_df["score"].astype(float).round(6)
        
        # Deterministic sorting: stable sort by score DESC, then candidate_id ASC
        merged_df = merged_df.sort_values(
            by=["score", "candidate_id"],
            ascending=[False, True],
            kind="mergesort"
        ).reset_index(drop=True)
        
        # Slice Top 100
        top_100_df = merged_df.head(100).copy()
        
        # Assign integer ranks 1-100
        top_100_df["rank"] = range(1, len(top_100_df) + 1)
        
        # Ensure exact schema column ordering
        final_df = top_100_df[["candidate_id", "rank", "score", "reasoning"]].copy()
        
        return final_df
