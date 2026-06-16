# src/ranking/ranking_engine.py
"""
Ranking Engine Module.
Coordinates candidate loading, signal calculations, final score computation, and ranking.

CRITICAL CONTRACT:
- Inputs: retrieved_candidates.parquet + candidate_features.parquet ONLY
- No JSONL re-parsing
- No min-max score normalization — raw weighted sum used for ranking
- Output: ranked DataFrame + diagnostics dict + debug records list
"""

import os
import time
import yaml
import numpy as np
import pandas as pd
from typing import Dict, Any, Tuple, List, Optional

from src.ranking.signal_calculator import calculate_candidate_signals


class RankingEngine:
    def __init__(self, weights_path: Optional[str] = None):
        # Load weights configuration
        self.weights = {
            "semantic_similarity": 0.15,
            "retrieval_alignment": 0.15,
            "production_ml_signal": 0.15,
            "ranking_system_signal": 0.15,
            "product_company_signal": 0.10,
            "evaluation_framework_signal": 0.08,
            "startup_mindset_signal": 0.07,
            "engagement_signal": 0.05,
            "notice_period_signal": 0.03,
            "location_signal": 0.02,
            "honeypot_penalty": 0.05,
            "research_penalty": 0.05,
            "consulting_only_penalty": 0.05
        }
        
        if weights_path and os.path.exists(weights_path):
            try:
                with open(weights_path, "r", encoding="utf-8") as f:
                    cfg = yaml.safe_load(f) or {}
                    file_weights = cfg.get("weights") or {}
                    for k, v in file_weights.items():
                        self.weights[k] = float(v)
            except Exception as e:
                print(f"Warning: Failed to load weights from {weights_path} ({e}). Using defaults.")

    def rank_candidates(
        self,
        retrieved_path: str,
        features_path: str
    ) -> Tuple[pd.DataFrame, Dict[str, Any], List[Dict[str, Any]]]:
        """
        Loads retrieved candidates, joins feature store, calculates ranking signals,
        computes raw weighted score, and returns ranked results.
        
        Args:
            retrieved_path: Path to retrieved_candidates.parquet (from Phase 4)
            features_path: Path to candidate_features.parquet (from Phase 2)
            
        Returns:
            Tuple of:
                - ranked DataFrame sorted by final_rank_score descending
                - diagnostics dictionary with summary statistics
                - debug_records list (one dict per candidate for ranking_debug.jsonl)
        """
        start_time = time.time()
        
        # 1. Load Parquet files only
        if not os.path.exists(retrieved_path):
            raise FileNotFoundError(f"Retrieved candidates Parquet not found: {retrieved_path}")
        if not os.path.exists(features_path):
            raise FileNotFoundError(f"Candidate features Parquet not found: {features_path}")
            
        retrieved_df = pd.read_parquet(retrieved_path)
        features_df = pd.read_parquet(features_path)
        
        print(f"Loaded {len(retrieved_df)} retrieved candidates, {len(features_df)} feature store entries.")
        
        # 2. Join: inner join on candidate_id to get feature-enriched retrieval pool
        merged_df = retrieved_df.merge(features_df, on="candidate_id", how="inner")
        print(f"Merged pool: {len(merged_df)} candidates (inner join).")
        
        if len(merged_df) == 0:
            print("Warning: No candidates matched between retrieval pool and feature store!")
        
        # 3. Calculate signals candidate-by-candidate using feature store columns only
        print("Calculating high-fidelity ranking signals from feature store...")
        records = []
        debug_records = []
        
        for _, row in merged_df.iterrows():
            cid = row["candidate_id"]
            row_dict = row.to_dict()
            
            # Calculate signals purely from precomputed features
            signals = calculate_candidate_signals(row_dict)
            
            # Semantic similarity from retrieval phase
            sem_sim = float(row.get("semantic_similarity", 0.5))
            
            # Compute raw final score — NO normalization
            # Positive signals weighted sum
            raw_score = (
                (self.weights["semantic_similarity"] * sem_sim) +
                (self.weights["retrieval_alignment"] * signals["retrieval_alignment"]) +
                (self.weights["production_ml_signal"] * signals["production_ml_signal"]) +
                (self.weights["ranking_system_signal"] * signals["ranking_system_signal"]) +
                (self.weights["product_company_signal"] * signals["product_company_signal"]) +
                (self.weights["evaluation_framework_signal"] * signals["evaluation_framework_signal"]) +
                (self.weights["startup_mindset_signal"] * signals["startup_mindset_signal"]) +
                (self.weights["engagement_signal"] * signals["engagement_signal"]) +
                (self.weights["notice_period_signal"] * signals["notice_period_signal"]) +
                (self.weights["location_signal"] * signals["location_signal"])
            )
            
            # Subtract penalties
            cons_penalty_weight = self.weights.get("consulting_only_penalty", self.weights.get("consulting_penalty", 0.05))
            raw_score -= (self.weights["honeypot_penalty"] * signals["honeypot_penalty"])
            raw_score -= (self.weights["research_penalty"] * signals["research_penalty"])
            raw_score -= (cons_penalty_weight * signals["consulting_penalty"])
            
            record = {
                "candidate_id": cid,
                "semantic_similarity": float(sem_sim),
                "retrieval_alignment": signals["retrieval_alignment"],
                "production_ml_signal": signals["production_ml_signal"],
                "ranking_system_signal": signals["ranking_system_signal"],
                "product_company_signal": signals["product_company_signal"],
                "evaluation_framework_signal": signals["evaluation_framework_signal"],
                "startup_mindset_signal": signals["startup_mindset_signal"],
                "engagement_signal": signals["engagement_signal"],
                "notice_period_signal": signals["notice_period_signal"],
                "location_signal": signals["location_signal"],
                "honeypot_penalty": signals["honeypot_penalty"],
                "research_penalty": signals["research_penalty"],
                "consulting_penalty": signals["consulting_penalty"],
                "final_rank_score": float(raw_score)
            }
            records.append(record)
            
            # Debug record with full signal breakdown for ranking_debug.jsonl
            debug_record = {
                "candidate_id": cid,
                "final_rank_score": float(raw_score),
                "signal_breakdown": {
                    "semantic_similarity": {"weight": self.weights["semantic_similarity"], "value": float(sem_sim), "contribution": self.weights["semantic_similarity"] * sem_sim},
                    "retrieval_alignment": {"weight": self.weights["retrieval_alignment"], "value": signals["retrieval_alignment"], "contribution": self.weights["retrieval_alignment"] * signals["retrieval_alignment"]},
                    "production_ml_signal": {"weight": self.weights["production_ml_signal"], "value": signals["production_ml_signal"], "contribution": self.weights["production_ml_signal"] * signals["production_ml_signal"]},
                    "ranking_system_signal": {"weight": self.weights["ranking_system_signal"], "value": signals["ranking_system_signal"], "contribution": self.weights["ranking_system_signal"] * signals["ranking_system_signal"]},
                    "product_company_signal": {"weight": self.weights["product_company_signal"], "value": signals["product_company_signal"], "contribution": self.weights["product_company_signal"] * signals["product_company_signal"]},
                    "evaluation_framework_signal": {"weight": self.weights["evaluation_framework_signal"], "value": signals["evaluation_framework_signal"], "contribution": self.weights["evaluation_framework_signal"] * signals["evaluation_framework_signal"]},
                    "startup_mindset_signal": {"weight": self.weights["startup_mindset_signal"], "value": signals["startup_mindset_signal"], "contribution": self.weights["startup_mindset_signal"] * signals["startup_mindset_signal"]},
                    "engagement_signal": {"weight": self.weights["engagement_signal"], "value": signals["engagement_signal"], "contribution": self.weights["engagement_signal"] * signals["engagement_signal"]},
                    "notice_period_signal": {"weight": self.weights["notice_period_signal"], "value": signals["notice_period_signal"], "contribution": self.weights["notice_period_signal"] * signals["notice_period_signal"]},
                    "location_signal": {"weight": self.weights["location_signal"], "value": signals["location_signal"], "contribution": self.weights["location_signal"] * signals["location_signal"]},
                },
                "penalty_breakdown": {
                    "honeypot_penalty": {"weight": self.weights["honeypot_penalty"], "value": signals["honeypot_penalty"], "deduction": self.weights["honeypot_penalty"] * signals["honeypot_penalty"]},
                    "research_penalty": {"weight": self.weights["research_penalty"], "value": signals["research_penalty"], "deduction": self.weights["research_penalty"] * signals["research_penalty"]},
                    "consulting_penalty": {"weight": cons_penalty_weight, "value": signals["consulting_penalty"], "deduction": cons_penalty_weight * signals["consulting_penalty"]},
                }
            }
            debug_records.append(debug_record)
            
        ranked_df = pd.DataFrame(records)
        
        # 4. Sort by raw final_rank_score descending, tie-break by candidate_id ascending
        if not ranked_df.empty:
            ranked_df = ranked_df.sort_values(
                by=["final_rank_score", "candidate_id"],
                ascending=[False, True]
            ).reset_index(drop=True)
            ranked_df["rank"] = ranked_df.index + 1
        
        # Also sort debug records to match ranked order
        debug_records.sort(key=lambda x: (-x["final_rank_score"], x["candidate_id"]))
        for i, dr in enumerate(debug_records):
            dr["rank"] = i + 1
        
        # 5. Compute diagnostics
        runtime = time.time() - start_time
        
        if not ranked_df.empty:
            top_score = float(ranked_df["final_rank_score"].max())
            median_score = float(ranked_df["final_rank_score"].median())
            bottom_score = float(ranked_df["final_rank_score"].min())
            mean_score = float(ranked_df["final_rank_score"].mean())
            score_std = float(ranked_df["final_rank_score"].std()) if len(ranked_df) > 1 else 0.0
            
            top_signals_distribution = {
                "retrieval_alignment": float(ranked_df["retrieval_alignment"].mean()),
                "production_ml_signal": float(ranked_df["production_ml_signal"].mean()),
                "ranking_system_signal": float(ranked_df["ranking_system_signal"].mean()),
                "product_company_signal": float(ranked_df["product_company_signal"].mean()),
                "evaluation_framework_signal": float(ranked_df["evaluation_framework_signal"].mean()),
                "startup_mindset_signal": float(ranked_df["startup_mindset_signal"].mean()),
                "engagement_signal": float(ranked_df["engagement_signal"].mean()),
                "notice_period_signal": float(ranked_df["notice_period_signal"].mean()),
                "location_signal": float(ranked_df["location_signal"].mean())
            }
            
            penalty_distribution = {
                "honeypot_penalty": float(ranked_df["honeypot_penalty"].mean()),
                "research_penalty": float(ranked_df["research_penalty"].mean()),
                "consulting_penalty": float(ranked_df["consulting_penalty"].mean())
            }
        else:
            top_score = 0.0
            median_score = 0.0
            bottom_score = 0.0
            mean_score = 0.0
            score_std = 0.0
            top_signals_distribution = {}
            penalty_distribution = {}
            
        diagnostics = {
            "candidate_count": len(ranked_df),
            "top_score": top_score,
            "median_score": median_score,
            "bottom_score": bottom_score,
            "mean_score": mean_score,
            "score_std": score_std,
            "runtime_seconds": float(runtime),
            "score_normalization": "none_raw_weighted_sum",
            "top_signals_distribution": top_signals_distribution,
            "penalty_distribution": penalty_distribution
        }
        
        return ranked_df, diagnostics, debug_records
