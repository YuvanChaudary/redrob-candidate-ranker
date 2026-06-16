# src/submission/submission_report_generator.py
"""
Submission Report Generator Module.
Creates the execution report JSON documenting final submission metrics and
validator checks.
"""

import os
import json
import pandas as pd


class SubmissionReportGenerator:
    @staticmethod
    def generate_report(df: pd.DataFrame, is_valid: bool, report_path: str) -> dict:
        """
        Generates and saves the final submission report JSON.
        
        Args:
            df: Validated submission DataFrame.
            is_valid: Outcome of schema validation.
            report_path: Path to write report.
            
        Returns:
            Dictionary containing compiled report data.
        """
        # Ensure target directory exists
        dir_name = os.path.dirname(report_path)
        if dir_name:
            os.makedirs(dir_name, exist_ok=True)
            
        # Extract metrics
        total_candidates = len(df)
        top_score = float(df["score"].max()) if not df.empty else 0.0
        min_score = float(df["score"].min()) if not df.empty else 0.0
        
        # Count duplicates
        num_duplicates = int(total_candidates - df["candidate_id"].nunique())
        
        # Construct report payload
        report_data = {
            "total_candidates_exported": int(total_candidates),
            "top_score": float(round(top_score, 6)),
            "min_score": float(round(min_score, 6)),
            "duplicate_check": num_duplicates,
            "schema_validation": "PASSED" if is_valid else "FAILED"
        }
        
        # Save JSON
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report_data, f, indent=2)
            
        return report_data
