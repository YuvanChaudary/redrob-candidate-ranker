# src/reasoning/reasoning_engine.py
"""
Reasoning Engine Module.
Orchestrates the candidates reasoning generation pipeline, merges ranking outputs with
the feature store, generates deterministic summaries, and compiles execution reports.
"""

import os
import json
import pandas as pd
from typing import Dict, Any, Tuple, List, Optional
from src.reasoning.reasoning_builder import ReasoningBuilder


class ReasoningEngine:
    def __init__(self, templates_path: Optional[str] = None):
        self.builder = ReasoningBuilder(templates_path)

    def run_reasoning_pipeline(
        self,
        ranking_path: str,
        features_path: str,
        output_path: str,
        report_path: str
    ) -> Dict[str, Any]:
        """
        Runs the full reasoning generation pipeline.
        
        Args:
            ranking_path: Path to top500_candidates.parquet
            features_path: Path to candidate_features.parquet
            output_path: Path to write candidate_reasoning.jsonl
            report_path: Path to write reasoning_report.json
            
        Returns:
            Diagnostics/Report summary dictionary.
        """
        # 1. Check inputs
        if not os.path.exists(ranking_path):
            raise FileNotFoundError(f"Ranking file not found: {ranking_path}")
        if not os.path.exists(features_path):
            raise FileNotFoundError(f"Feature store file not found: {features_path}")
            
        # 2. Load data
        ranking_df = pd.read_parquet(ranking_path)
        features_df = pd.read_parquet(features_path)
        
        if ranking_df.empty:
            raise ValueError(f"Ranking dataframe is empty at {ranking_path}")
            
        # 3. Merge: keep candidate ordering from ranking_df
        # Inner join to get feature store data, maintaining ranking_df row order
        merged_df = ranking_df.merge(features_df, on="candidate_id", how="inner", suffixes=("", "_feat"))
        
        # Restore sorted order by final_rank_score descending, tie-break by candidate_id ascending
        if not merged_df.empty:
            merged_df = merged_df.sort_values(
                by=["final_rank_score", "candidate_id"],
                ascending=[False, True]
            ).reset_index(drop=True)

        # 4. Generate reasoning candidate by candidate
        results = []
        for _, row in merged_df.iterrows():
            row_dict = row.to_dict()
            res = self.builder.build_candidate_reasoning(row_dict)
            results.append(res)
            
        total_processed = len(results)
        
        # 5. Compute metrics
        total_words = 0
        shipper_count = 0
        retrieval_count = 0
        prod_ml_count = 0
        
        cleaned_results = []
        for res in results:
            total_words += len(res["final_summary"].split())
            if res["_shipper_over_researcher"]:
                shipper_count += 1
            if res["_retrieval_active"]:
                retrieval_count += 1
            if res["_production_ml_active"]:
                prod_ml_count += 1
                
            # Strip internal tracking fields
            cleaned_res = {
                "candidate_id": res["candidate_id"],
                "final_rank_score": res["final_rank_score"],
                "reasoning": res["reasoning"],
                "final_summary": res["final_summary"]
            }
            cleaned_results.append(cleaned_res)
            
        avg_reasoning_length = float(round(total_words / total_processed, 2)) if total_processed > 0 else 0.0
        shipper_coverage = float(round(shipper_count / total_processed, 2)) if total_processed > 0 else 0.0
        retrieval_frequency = float(round(retrieval_count / total_processed, 2)) if total_processed > 0 else 0.0
        prod_ml_frequency = float(round(prod_ml_count / total_processed, 2)) if total_processed > 0 else 0.0
        
        # 6. Save output JSONL
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            for item in cleaned_results:
                f.write(json.dumps(item, default=str) + "\n")
                
        # 7. Create report
        report = {
            "total_candidates_processed": int(total_processed),
            "avg_reasoning_length": avg_reasoning_length,
            "top_signal_frequency": {
                "production_ml": prod_ml_frequency,
                "retrieval": retrieval_frequency
            },
            "hidden_intent_coverage": {
                "shipper_over_researcher": shipper_coverage
            }
        }
        
        os.makedirs(os.path.dirname(report_path), exist_ok=True)
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
            
        return report
