# scripts/run_reasoning.py
"""
Pipeline execution script for the Phase 6 Transparent Reasoning Engine.
Transforms ranked candidates into structured, signal-driven reasoning strings.

CLI Command:
python scripts/run_reasoning.py --input data/ranking/top500_candidates.parquet --output data/reasoning/candidate_reasoning.jsonl
"""

import os
import sys
import argparse
import time

# Add repository root to python path to resolve local imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from src.reasoning.reasoning_engine import ReasoningEngine


def main():
    start_time = time.time()
    
    parser = argparse.ArgumentParser(description="Run transparent reasoning engine on ranked candidates.")
    parser.add_argument("--input", default="data/ranking/top500_candidates.parquet",
                        help="Path to the ranked candidates Parquet file.")
    parser.add_argument("--features", default="data/processed/candidate_features.parquet",
                        help="Path to the candidate features Parquet file.")
    parser.add_argument("--output", default="data/reasoning/candidate_reasoning.jsonl",
                        help="Path to output the candidate reasoning JSONL file.")
    parser.add_argument("--report", default="reports/reasoning_report.json",
                        help="Path to write the final diagnostics JSON report.")
    parser.add_argument("--templates", default="configs/reasoning_templates.yaml",
                        help="Path to the reasoning templates YAML config.")
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("REDROB TRANSPARENT REASONING ENGINE PIPELINE")
    print("=" * 80)
    print(f"Input Candidates:   {args.input}")
    print(f"Candidate Features: {args.features}")
    print(f"Output JSONL:       {args.output}")
    print(f"Output Report:      {args.report}")
    print(f"Templates Path:     {args.templates}")
    print("-" * 80)

    # Initialize and execute engine
    try:
        engine = ReasoningEngine(templates_path=args.templates)
        report = engine.run_reasoning_pipeline(
            ranking_path=args.input,
            features_path=args.features,
            output_path=args.output,
            report_path=args.report
        )
    except Exception as e:
        print(f"Error executing reasoning engine: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
        
    elapsed = time.time() - start_time
    
    print("\n" + "=" * 50)
    print("REASONING PIPELINE COMPLETED")
    print("=" * 50)
    print(f"Total Candidates Processed:   {report['total_candidates_processed']}")
    print(f"Average Reasoning Length:     {report['avg_reasoning_length']} words")
    print("Top Signal Frequencies:")
    print(f" - Production ML Alignment:    {report['top_signal_frequency']['production_ml']:.2%}")
    print(f" - Retrieval System Alignment: {report['top_signal_frequency']['retrieval']:.2%}")
    print("Hidden Intent Coverages:")
    print(f" - Shipper vs Researcher:      {report['hidden_intent_coverage']['shipper_over_researcher']:.2%}")
    print(f"Total Runtime:                {elapsed:.4f} seconds")
    print("=" * 50)
    print("Success: Reasoning pipeline completed and verified.")


if __name__ == "__main__":
    main()
