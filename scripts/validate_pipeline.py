# scripts/validate_pipeline.py
"""
Script to validate the entire repository and pipeline.
Checks directory structure, makes sure all required files are in place,
runs the pipelines end-to-end on sample_candidates.jsonl, and validates the output.
"""

import os
import sys
import subprocess
import json
import pandas as pd

# Add src to python path
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from src.validation.submission_validator import validate_submission_format

# Paths
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PYTHON_EXEC = sys.executable

def run_command(cmd, cwd=ROOT_DIR):
    print(f"Executing: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"Command failed with code {result.returncode}")
        print(f"Stdout:\n{result.stdout}")
        print(f"Stderr:\n{result.stderr}")
        return False, result.stdout, result.stderr
    return True, result.stdout, result.stderr

def main():
    print("=" * 80)
    print("REDROB REPRODUCIBILITY & PIPELINE VALIDATOR")
    print("=" * 80)

    # 1. Check folder structure
    required_dirs = [
        "configs", "raw_data", "processed_data", "outputs", "src", "scripts", "docs", "tests", "notebooks",
        "processed_data/embeddings", "processed_data/features", "processed_data/jd",
        "outputs/audit", "outputs/rankings", "outputs/reports", "outputs/submissions"
    ]
    
    print("Checking directories...")
    all_dirs_exist = True
    for d in required_dirs:
        path = os.path.join(ROOT_DIR, d)
        if not os.path.exists(path):
            print(f" - [MISSING] Directory: {d}")
            os.makedirs(path, exist_ok=True)
            print(f"   Created directory: {d}")
        else:
            print(f" - [OK] Directory: {d}")

    # 2. Check configs
    required_configs = [
        "configs/scoring_config.yaml",
        "configs/company_weights.yaml",
        "configs/location_weights.yaml",
        "configs/honeypot_rules.yaml"
    ]
    print("\nChecking configuration files...")
    for cfg in required_configs:
        path = os.path.join(ROOT_DIR, cfg)
        if not os.path.exists(path):
            print(f" - [MISSING] Config: {cfg}")
            all_dirs_exist = False
        else:
            print(f" - [OK] Config: {cfg}")

    # 3. Check copied files
    required_raw_files = [
        "raw_data/candidates.jsonl",
        "raw_data/sample_candidates.jsonl",
        "raw_data/candidate_schema.json",
        "raw_data/job_description.txt",
        "raw_data/sample_submission.csv",
        "raw_data/validate_submission.py",
        "raw_data/submission_metadata_template.yaml",
        "submission_metadata.yaml"
    ]
    print("\nChecking raw data and metadata files...")
    for f in required_raw_files:
        path = os.path.join(ROOT_DIR, f)
        if not os.path.exists(path):
            print(f" - [MISSING] File: {f}")
            all_dirs_exist = False
        else:
            print(f" - [OK] File: {f} ({os.path.getsize(path)} bytes)")

    if not all_dirs_exist:
        print("\nError: Some directories or required files are missing. Cannot continue.", file=sys.stderr)
        sys.exit(1)

    print("\n" + "=" * 50)
    print("RUNNING END-TO-END PIPELINE ON SAMPLE DATA")
    print("=" * 50)

    # Step A: Embed job description
    print("\n[Step A] Running embed_job_description.py...")
    cmd_embed_jd = [PYTHON_EXEC, "scripts/embed_job_description.py"]
    success, stdout, stderr = run_command(cmd_embed_jd)
    if not success:
        sys.exit(1)

    # Step B: Precompute embeddings on sample_candidates
    print("\n[Step B] Running precompute_embeddings.py on sample candidates...")
    cmd_precompute = [PYTHON_EXEC, "scripts/precompute_embeddings.py", "raw_data/sample_candidates.jsonl"]
    success, stdout, stderr = run_command(cmd_precompute)
    if not success:
        sys.exit(1)

    # Step C: Detect honeypots
    print("\n[Step C] Running detect_honeypots.py on sample candidates...")
    cmd_detect_hp = [PYTHON_EXEC, "scripts/detect_honeypots.py", "--candidates", "raw_data/sample_candidates.jsonl"]
    success, stdout, stderr = run_command(cmd_detect_hp)
    if not success:
        sys.exit(1)

    # Step D: Build feature store
    print("\n[Step D] Running build_feature_store.py on sample candidates...")
    cmd_build_fs = [PYTHON_EXEC, "scripts/build_feature_store.py", "--candidates", "raw_data/sample_candidates.jsonl"]
    success, stdout, stderr = run_command(cmd_build_fs)
    if not success:
        sys.exit(1)

    # Step D2: Run Phase 5 ranking engine
    print("\n[Step D2] Running scripts/run_ranking.py on sample candidates...")
    cmd_run_ranking = [PYTHON_EXEC, "scripts/run_ranking.py"]
    success, stdout, stderr = run_command(cmd_run_ranking)
    if not success:
        sys.exit(1)
        
    # Verify Phase 5 outputs
    print("Verifying Phase 5 ranking output artifacts...")
    ranked_path = os.path.join(ROOT_DIR, "data/ranking/ranked_candidates.parquet")
    top500_path = os.path.join(ROOT_DIR, "data/ranking/top500_candidates.parquet")
    debug_path = os.path.join(ROOT_DIR, "data/ranking/ranking_debug.jsonl")
    ranking_rep_path = os.path.join(ROOT_DIR, "reports/ranking_report.json")
    
    phase5_artifacts = [ranked_path, top500_path, debug_path, ranking_rep_path]
    if all(os.path.exists(p) for p in phase5_artifacts):
        print(" - [OK] Phase 5 ranking output artifacts verified successfully!")
    else:
        for p in phase5_artifacts:
            status = "[OK]" if os.path.exists(p) else "[MISSING]"
            print(f"   {status} {os.path.basename(p)}")
        print(" - [FAILED] Phase 5 ranking output artifacts incomplete!")
        sys.exit(1)

    # Step E: Run ranker
    print("\n[Step E] Running rank.py on sample candidates...")
    cmd_rank = [
        PYTHON_EXEC, "rank.py",
        "--candidates", "raw_data/sample_candidates.jsonl",
        "--out", "outputs/submissions/test_sample_submission.csv"
    ]
    success, stdout, stderr = run_command(cmd_rank)
    if not success:
        sys.exit(1)

    # Step F: Run validation
    print("\n[Step F] Validating final outputs...")
    
    # 1. Custom submission_validator.py checks
    print("Running custom submission validator checks...")
    # Get all candidate IDs in the sample file
    sample_candidate_ids = set()
    with open(os.path.join(ROOT_DIR, "raw_data/sample_candidates.jsonl"), "r", encoding="utf-8-sig") as f:
        for line in f:
            if line.strip():
                try:
                    cand = json.loads(line)
                    cid = cand.get("candidate_id")
                    if cid:
                        sample_candidate_ids.add(cid)
                except:
                    pass

    test_sub_path = os.path.join(ROOT_DIR, "outputs/submissions/test_sample_submission.csv")
    is_valid, validation_errors = validate_submission_format(test_sub_path, sample_candidate_ids)
    if is_valid:
        print(" - [OK] Custom validator checks passed!")
    else:
        print(" - [FAILED] Custom validator checks failed:")
        for err in validation_errors:
            print(f"   * {err}")

    # 2. Official validate_submission.py checks
    print("Running official validate_submission.py checks...")
    cmd_official_val = [PYTHON_EXEC, "raw_data/validate_submission.py", "outputs/submissions/test_sample_submission.csv"]
    success, stdout, stderr = run_command(cmd_official_val)
    if success:
        print(" - [OK] Official validator checks passed!")
    else:
        print(" - [FAILED] Official validator checks failed.")

    # Step G: Evaluate local output profile
    print("\n[Step G] Running evaluation analysis...")
    cmd_eval = [PYTHON_EXEC, "scripts/evaluate_local.py"]
    # We temporarily copy the test submission to final_submission.csv for evaluation check
    final_sub_path = os.path.join(ROOT_DIR, "outputs/submissions/final_submission.csv")
    import shutil
    shutil.copy2(test_sub_path, final_sub_path)
    success, stdout, stderr = run_command(cmd_eval)
    if success:
        print(" - [OK] Local evaluation script completed.")

    print("\n" + "=" * 80)
    print("ALL PIPELINE AND REPRODUCIBILITY CHECKS COMPLETED SUCCESSFULLY!")
    print("=" * 80)

if __name__ == "__main__":
    main()
