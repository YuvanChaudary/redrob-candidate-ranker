# src/submission/export_formatter.py
"""
Export Formatter Module.
Handles writing the final submission DataFrame to a CSV file using strict
UTF-8 encoding and standard escaping formatting to ensure reproducibility.
"""

import os
import pandas as pd


class ExportFormatter:
    @staticmethod
    def export_to_csv(df: pd.DataFrame, output_path: str) -> None:
        """
        Exports DataFrame to CSV with strict UTF-8 encoding and escaping.
        """
        # Ensure target directory exists
        dir_name = os.path.dirname(output_path)
        if dir_name:
            os.makedirs(dir_name, exist_ok=True)
            
        # Write to CSV
        # index=False ensures rank column acts as the sequential row identifier
        # encoding="utf-8" ensures standard unicode representation
        # lineterminator="\n" enforces consistent line breaks across OS environments
        df.to_csv(
            output_path,
            index=False,
            encoding="utf-8",
            lineterminator="\n"
        )
