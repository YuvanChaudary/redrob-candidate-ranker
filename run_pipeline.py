# run_pipeline.py
"""
End-to-End Pipeline Orchestrator.
Sequentially runs all stages of the candidate retrieval and ranking pipeline.
Supports 'online' (sample) and 'full' (all candidates) execution modes.
"""

import os
import sys
import argparse
import subprocess
import shutil


def run_step(cmd, desc):
    print("=" * 80)
    print(f"STEP: {desc}")
    print(f"Command: {' '.join(cmd)}")
    print("=" * 80)
    
    # Force single-threading in PyTorch/OpenMP/MKL to prevent subprocess deadlocks on Windows CPU
    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = "1"
    env["MKL_NUM_THREADS"] = "1"
    env["OPENBLAS_NUM_THREADS"] = "1"
    env["VECLIB_MAXIMUM_THREADS"] = "1"
    env["NUMEXPR_NUM_THREADS"] = "1"
    env["TOKENIZERS_PARALLELISM"] = "false"
    
    # Run the process and write output directly to stdout/stderr in real time
    result = subprocess.run(cmd, stdout=sys.stdout, stderr=sys.stderr, text=True, env=env)
    if result.returncode != 0:
        print(f"\nERROR: Step '{desc}' failed with exit code {result.returncode}", file=sys.stderr)
        sys.exit(result.returncode)
    print(f"Step '{desc}' completed successfully.\n")


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(line_buffering=True)
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(line_buffering=True)
    parser = argparse.ArgumentParser(description="Redrob End-to-End Pipeline Runner")
    parser.add_argument("--mode", choices=["online", "full"], default="online",
                        help="Execution mode (online: sample, full: all 100k candidates)")
    args = parser.parse_args()

    python_bin = sys.executable
    print(f"Starting unified pipeline in {args.mode.upper()} mode...")
    print(f"Python Environment: {python_bin}")

    # Step 1: Build Job Description profile and embeddings
    run_step([python_bin, "scripts/build_jd_profile.py"], "Build JD Profile JSON")
    run_step([python_bin, "scripts/embed_job_description.py"], "Precompute JD Embedding")

    if args.mode == "online":
        # Online Mode: Runs on 100 sample candidates for quick validation
        candidates_file = "raw_data/sample_candidates.jsonl"
        
        # Precompute embeddings on sample
        run_step([python_bin, "scripts/precompute_embeddings.py", candidates_file], "Precompute Sample Candidate Embeddings")
        
        # Copy sample embeddings and mapping files to data/ where subsequent steps load them
        print("Moving sample embeddings and mapping to data/ directory...")
        os.makedirs("data", exist_ok=True)
        shutil.copy2("processed_data/embeddings/precomputed_embeddings.npy", "data/precomputed_embeddings.npy")
        shutil.copy2("processed_data/embeddings/candidate_id_mapping.json", "data/candidate_id_mapping.json")
        
        # Build feature store on sample candidates
        run_step([python_bin, "scripts/build_feature_store.py", "--candidates", candidates_file], "Extract Features (Sample)")
        
        # Run Semantic Retrieval with sample bypass check enabled
        run_step([python_bin, "scripts/run_retrieval.py", "--sample"], "Run Semantic Retrieval (Sample)")
        
    else:
        # Full Mode: Runs on the full database of 100,000 candidates
        candidates_file = "raw_data/candidates.jsonl"
        
        # Ensure precomputed embeddings are present (avoids slow CPU encoding of 100k candidates)
        if not os.path.exists("data/precomputed_embeddings.npy") or not os.path.exists("data/candidate_id_mapping.json"):
            print("Error: Full precomputed embeddings are missing from the data/ folder.", file=sys.stderr)
            print("Please ensure data/precomputed_embeddings.npy and data/candidate_id_mapping.json are present.", file=sys.stderr)
            sys.exit(1)
            
        # Build feature store on full candidates
        run_step([python_bin, "scripts/build_feature_store.py", "--candidates", candidates_file], "Extract Features (Full)")
        
        # Run Semantic Retrieval
        run_step([python_bin, "scripts/run_retrieval.py"], "Run Semantic Retrieval (Full)")

    # Step 2: Run ranking, reasoning, and submission packaging
    run_step([python_bin, "scripts/run_ranking.py"], "Compute Rankings and Score Signals")
    run_step([python_bin, "scripts/run_reasoning.py"], "Generate Deterministic Reasoning summaries")
    run_step([python_bin, "scripts/run_submission.py"], "Package Submission and Verify Compliance")

    print("=" * 80)
    print(f"PIPELINE RUN COMPLETED SUCCESSFULLY IN {args.mode.upper()} MODE!")
    print("=" * 80)


if __name__ == "__main__":
    main()
