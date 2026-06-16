# scripts/run_submission.py
"""
Pipeline execution script for the Phase 7 Submission Packaging.
Loads ranked candidates and reasoning, applies stable sort, validates the schema,
and writes the submission package.

CLI Command:
python scripts/run_submission.py --ranking data/ranking/top500_candidates.parquet --reasoning data/reasoning/candidate_reasoning.jsonl --output data/submission/team_submission.csv
"""

import os
import sys
import argparse
import time

# Add repository root to python path to resolve local imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from src.submission.submission_builder import SubmissionBuilder
from src.submission.submission_schema_validator import validate_submission_df
from src.submission.export_formatter import ExportFormatter
from src.submission.submission_report_generator import SubmissionReportGenerator


def main():
    start_time = time.time()
    
    parser = argparse.ArgumentParser(description="Package ranked candidates into final submission format.")
    parser.add_argument("--ranking", default="data/ranking/top500_candidates.parquet",
                        help="Path to the ranked candidates Parquet file.")
    parser.add_argument("--reasoning", default="data/reasoning/candidate_reasoning.jsonl",
                        help="Path to the candidate reasoning JSONL file.")
    parser.add_argument("--output", default="data/submission/team_submission.csv",
                        help="Path to output the final submission CSV file.")
    parser.add_argument("--report", default="reports/submission_report.json",
                        help="Path to write the final submission JSON report.")
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("REDROB SUBMISSION PACKAGING ENGINE PIPELINE")
    print("=" * 80)
    print(f"Ranked Candidates: {args.ranking}")
    print(f"Candidate Reasons: {args.reasoning}")
    print(f"Output Submission: {args.output}")
    print(f"Output Report:     {args.report}")
    print("-" * 80)

    try:
        # 1. Build submission candidate pool
        builder = SubmissionBuilder(seed=42)
        print("Constructing submission dataframe...")
        submission_df = builder.build_submission(
            ranking_path=args.ranking,
            reasoning_path=args.reasoning
        )
        
        # 2. Validate DataFrame against strict hackathon validation rules
        print("Validating submission constraints...")
        is_valid, validation_errors = validate_submission_df(submission_df)
        
        if not is_valid:
            print("Validation FAILED! Listing format errors:", file=sys.stderr)
            for err in validation_errors:
                print(f" - Error: {err}", file=sys.stderr)
            # Compile report with failed status
            SubmissionReportGenerator.generate_report(submission_df, is_valid=False, report_path=args.report)
            sys.exit(1)
            
        print("Success: Validation passed (100% schema compliant).")
        
        # 3. Export to CSV
        print(f"Exporting to CSV at: {args.output}")
        ExportFormatter.export_to_csv(submission_df, args.output)
        
        # 4. Generate diagnostics report
        print(f"Generating submission report at: {args.report}")
        report = SubmissionReportGenerator.generate_report(submission_df, is_valid=True, report_path=args.report)
        
    except Exception as e:
        print(f"Error packaging final submission: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
        
    elapsed = time.time() - start_time
    
    print("\n" + "=" * 50)
    print("SUBMISSION ENGINE COMPLETED")
    print("=" * 50)
    print(f"Candidates Exported:    {report['total_candidates_exported']}")
    print(f"Top Score:              {report['top_score']:.6f}")
    print(f"Minimum Score:          {report['min_score']:.6f}")
    print(f"Duplicate Count:        {report['duplicate_check']}")
    print(f"Validation Status:      {report['schema_validation']}")
    print(f"Total Runtime:          {elapsed:.4f} seconds")
    print("=" * 50)
    print("Success: Final submission package created and ready for validator.")


if __name__ == "__main__":
    main()
