# src/retrieval/retrieval_engine.py
"""
Retrieval Engine Module.
Executes a two-stage retrieval pipeline:
Stage A: Semantic Recall (L2-normalized cosine similarity for all candidates -> Top 5000).
Stage B: Lightweight Retrieval Scoring (Heuristics applied only to the Top 5000 -> Top 2000).
"""

import numpy as np
import pandas as pd
from typing import Dict, Any, List, Tuple

class RetrievalEngine:
    def __init__(self, jd_profile: Dict[str, Any]):
        self.jd_profile = jd_profile
        
        # Extract target weights and bounds
        self.must_haves = [s.lower() for s in jd_profile.get("must_have_signals", [])]
        self.target_titles = [t.lower() for t in jd_profile.get("target_titles", [])]
        self.target_locations = [loc.lower() for loc in jd_profile.get("target_locations", [])]
        
        exp_range = jd_profile.get("experience_range") or {}
        self.exp_min = float(exp_range.get("minimum", 5.0))
        self.exp_pref = float(exp_range.get("preferred", 6.0))
        self.exp_max = float(exp_range.get("maximum", 9.0))

    def retrieve_candidates(
        self,
        jd_embedding: np.ndarray,
        candidate_embeddings: np.ndarray,
        candidate_ids: List[str],
        features_df: pd.DataFrame
    ) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
        """
        Runs the two-stage semantic retrieval pipeline.
        
        Stage A: Semantic Recall
        - Normalizes candidate and JD embeddings.
        - Calculates cosine similarity using matrix multiplication.
        - Identifies Top 5000 candidates by similarity.
        
        Stage B: Lightweight Retrieval Scoring
        - Evaluates heuristics ONLY on the Top 5000 candidates.
        - Computes the final retrieval score.
        - Selects and returns the Top 2000 candidates.
        """
        # --- Stage A: Semantic Recall ---
        if jd_embedding.ndim > 1:
            jd_embedding = jd_embedding.flatten()
            
        # L2 normalize JD embedding
        jd_norm = np.linalg.norm(jd_embedding)
        jd_norm_val = jd_embedding / jd_norm if jd_norm > 0 else jd_embedding
        
        # L2 normalize Candidate embeddings
        cand_norms = np.linalg.norm(candidate_embeddings, axis=1, keepdims=True)
        # Avoid division by zero
        cand_norm_vals = np.where(cand_norms > 0, candidate_embeddings / cand_norms, candidate_embeddings)
        
        # Calculate cosine similarity using @ matrix multiplication
        similarities = cand_norm_vals @ jd_norm_val
        
        # Create a mapping of candidate_id -> similarity
        sim_series = pd.Series(similarities, index=candidate_ids)
        
        # Keep top 5000 by semantic similarity
        top_k_recall = min(5000, len(candidate_ids))
        top_sem_ids = sim_series.nlargest(top_k_recall).index.tolist()
        
        # Filter features DataFrame to the recalled subset (Stage B optimization)
        recalled_df = features_df[features_df["candidate_id"].isin(top_sem_ids)].copy()
        
        # Add similarity column
        recalled_df["semantic_similarity"] = recalled_df["candidate_id"].map(sim_series)
        
        # Get Top 5000 Similarity Cutoff
        top5000_cutoff = float(recalled_df["semantic_similarity"].min()) if not recalled_df.empty else 0.0
        
        # --- Stage B: Lightweight Retrieval Scoring (Heuristics on Top 5000 only) ---
        # A. must_have_match (Fraction of must-have signals satisfied)
        # must_haves: retrieval, ranking, production_ml, python
        # Map to columns: has_retrieval, has_ranking, has_ml, has_python
        col_mapping = {
            "retrieval": "has_retrieval",
            "ranking": "has_ranking",
            "production_ml": "has_ml",
            "python": "has_python"
        }
        
        present_cols = [col_mapping[mh] for mh in self.must_haves if mh in col_mapping and col_mapping[mh] in recalled_df.columns]
        if present_cols:
            recalled_df["must_have_match"] = recalled_df[present_cols].mean(axis=1).astype(np.float32)
        else:
            recalled_df["must_have_match"] = 0.0
            
        # B. title_alignment
        if self.target_titles:
            # Check matches (case-insensitive)
            title_match = recalled_df["title_category"].str.lower().isin(self.target_titles)
            # Alignment score scales with title_seniority_score (up to 5)
            seniority_norm = recalled_df["title_seniority_score"] / 5.0
            recalled_df["title_alignment"] = np.where(title_match, seniority_norm, 0.0).astype(np.float32)
        else:
            recalled_df["title_alignment"] = 0.5
            
        # C. experience_alignment
        yoe = recalled_df["years_of_experience"]
        in_range = (yoe >= self.exp_min) & (yoe <= self.exp_max)
        preferred_match = yoe >= self.exp_pref
        
        exp_score = np.where(in_range, np.where(preferred_match, 1.0, 0.8), 
                             np.maximum(0.0, 1.0 - np.abs(yoe - self.exp_pref) * 0.15))
        recalled_df["experience_alignment"] = exp_score.astype(np.float32)
        
        # D. company_signal (product_company_score normalized)
        recalled_df["company_signal"] = np.clip(recalled_df["product_company_score"] / 15.0, 0.0, 1.0).astype(np.float32)
        
        # E. location_alignment
        loc_match = recalled_df["location"].str.lower().str.contains("|".join(self.target_locations), na=False)
        tier1_match = recalled_df["is_tier1_city"]
        
        loc_score = np.where(loc_match, 1.0, np.where(tier1_match, 0.5, 0.1))
        recalled_df["location_alignment"] = loc_score.astype(np.float32)
        
        # F. honeypot_risk (normalized to [0.0, 1.0] based on max weight 7.0)
        recalled_df["honeypot_risk"] = np.minimum(1.0, recalled_df["honeypot_score"] / 7.0).astype(np.float32)
        
        # --- 4. Final Retrieval Score Combination (Honeypot penalty is subtracted) ---
        recalled_df["retrieval_score"] = (
            (0.65 * recalled_df["semantic_similarity"]) +
            (0.10 * recalled_df["must_have_match"]) +
            (0.08 * recalled_df["title_alignment"]) +
            (0.05 * recalled_df["experience_alignment"]) +
            (0.05 * recalled_df["company_signal"]) +
            (0.02 * recalled_df["location_alignment"]) -
            (0.05 * recalled_df["honeypot_risk"])
        ).astype(np.float32)
        
        # --- 5. Selection and Recall ---
        # Sort and select top 2000
        top_k_select = min(2000, len(recalled_df))
        retrieved_df = recalled_df.nlargest(top_k_select, "retrieval_score")
        
        # Cutoffs and distribution stats
        top2000_cutoff = float(retrieved_df["retrieval_score"].min()) if not retrieved_df.empty else 0.0
        
        output_cols = [
            "candidate_id", "semantic_similarity", "must_have_match", "title_alignment",
            "experience_alignment", "company_signal", "location_alignment",
            "honeypot_risk", "retrieval_score"
        ]
        
        final_top5000_df = recalled_df[output_cols].copy()
        final_retrieved_df = retrieved_df[output_cols].copy()
        
        # Top 20 Preview
        top_20_preview = retrieved_df.head(20)[["candidate_id", "retrieval_score", "semantic_similarity"]].to_dict(orient="records")
        
        report_stats = {
            "candidate_count": len(candidate_ids),
            "top5000_cutoff": float(top5000_cutoff),  # type: ignore[arg-type]
            "top2000_cutoff": float(top2000_cutoff),  # type: ignore[arg-type]
            "similarity_mean": float(similarities.mean()) if len(similarities) > 0 else 0.0,
            "similarity_std": float(similarities.std()) if len(similarities) > 0 else 0.0,
            "retrieved_candidates": len(final_retrieved_df),
            "top_20_candidate_preview": top_20_preview
        }
        
        return final_top5000_df, final_retrieved_df, report_stats
