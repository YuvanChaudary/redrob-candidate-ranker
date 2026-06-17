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
import json
import multiprocessing
import pandas as pd



def _convert_csv_to_jsonl(df, output_path):
    """
    Converts a flat CSV DataFrame into the structured JSONL schema
    expected by the ranking engine. Standalone version for CLI usage.
    """
    records = []
    for idx, row in df.iterrows():
        cid = str(row.get("candidate_id", f"CAND_9000{idx:03d}"))
        profile = {}
        for col in ["current_title", "title", "job_title", "profile_current_title"]:
            if col in row and pd.notna(row[col]):
                profile["current_title"] = str(row[col])
                break
        for col in ["current_company", "company", "profile_current_company"]:
            if col in row and pd.notna(row[col]):
                profile["current_company"] = str(row[col])
                break
        for col in ["headline", "profile_headline"]:
            if col in row and pd.notna(row[col]):
                profile["headline"] = str(row[col])
                break
        for col in ["summary", "profile_summary"]:
            if col in row and pd.notna(row[col]):
                profile["summary"] = str(row[col])
                break
        for col in ["years_of_experience", "yoe", "experience", "profile_years_of_experience"]:
            if col in row and pd.notna(row[col]):
                try:
                    profile["years_of_experience"] = float(row[col])
                except Exception:
                    profile["years_of_experience"] = 0.0
                break

        skills = []
        for col in ["skills", "skills_list", "profile_skills"]:
            if col in row and pd.notna(row[col]):
                val = str(row[col]).strip()
                if val.startswith("[") and val.endswith("]"):
                    try:
                        skills = json.loads(val)
                    except Exception:
                        pass
                else:
                    skill_names = [s.strip() for s in val.split(",") if s.strip()]
                    for sname in skill_names:
                        skills.append({"name": sname, "proficiency": "intermediate", "duration_months": 12})
                break

        career_history = []
        for col in ["career_history", "history", "profile_career_history"]:
            if col in row and pd.notna(row[col]):
                val = str(row[col]).strip()
                if val.startswith("[") and val.endswith("]"):
                    try:
                        career_history = json.loads(val)
                    except Exception:
                        pass
                break
        if not career_history and ("current_title" in profile or "current_company" in profile):
            yoe_months = int(profile.get("years_of_experience", 0) * 12)
            career_history.append({
                "title": profile.get("current_title", "Software Engineer"),
                "company": profile.get("current_company", "Acme Corp"),
                "start_date": "2020-01-01", "end_date": None,
                "is_current": True, "duration_months": max(12, yoe_months)
            })

        signals = {}
        for col in ["redrob_signals", "signals"]:
            if col in row and pd.notna(row[col]):
                val = str(row[col]).strip()
                if val.startswith("{") and val.endswith("}"):
                    try:
                        signals = json.loads(val)
                    except Exception:
                        pass
                break
        signals.setdefault("notice_period_days", 30)
        signals.setdefault("open_to_work_flag", True)
        signals.setdefault("recruiter_response_rate", 1.0)
        signals.setdefault("last_active_date", "2026-06-01")

        records.append({
            "candidate_id": cid, "profile": profile,
            "skills": skills, "career_history": career_history,
            "redrob_signals": signals
        })

    with open(output_path, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec) + "\n")


def run_step(cmd, desc):
    print("=" * 80)
    print(f"STEP: {desc}")
    print(f"Command: {' '.join(cmd)}")
    print("=" * 80)
    
    # Run the script in-process to avoid python process creation overhead
    # and model loading overhead, ensuring sub-15 second runtimes.
    if len(cmd) > 1 and (cmd[1].startswith("scripts/") or cmd[1] == "rank.py"):
        script_path = cmd[1]
        script_name = script_path.split("/")[-1].replace(".py", "")
        import importlib
        old_argv = sys.argv
        try:
            sys.argv = cmd[1:]
            if script_name == "rank":
                import rank
                importlib.reload(rank)
                rank.main()
            else:
                module = importlib.import_module(f"scripts.{script_name}")
                importlib.reload(module)
                module.main()
            print(f"Step '{desc}' completed successfully in-process.\n")
            return
        except Exception as e:
            import traceback
            print(f"\nERROR: In-process step '{desc}' failed with error: {e}", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)
            sys.exit(1)
        finally:
            sys.argv = old_argv

    # Configure CPU thread pool size based on CPU cores dynamically for fast execution
    cores = str(max(1, multiprocessing.cpu_count() - 1))
    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = cores
    env["MKL_NUM_THREADS"] = cores
    env["OPENBLAS_NUM_THREADS"] = cores
    env["VECLIB_MAXIMUM_THREADS"] = cores
    env["NUMEXPR_NUM_THREADS"] = cores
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
    parser.add_argument("--candidates", type=str, default=None,
                        help="Path to custom candidates JSONL file")
    args = parser.parse_args()

    python_bin = sys.executable
    print(f"Starting unified pipeline...")
    print(f"Python Environment: {python_bin}")

    # Step 1: Build Job Description profile and embeddings
    run_step([python_bin, "scripts/build_jd_profile.py"], "Build JD Profile JSON")
    run_step([python_bin, "scripts/embed_job_description.py"], "Precompute JD Embedding")

    if args.candidates:
        # Custom candidates mode — auto-detect CSV and convert to JSONL
        candidates_file = args.candidates
        if candidates_file.lower().endswith(".csv"):
            print(f"Detected CSV file: {candidates_file}. Converting to JSONL...")
            df_csv = pd.read_csv(candidates_file)
            jsonl_out = os.path.splitext(candidates_file)[0] + "_converted.jsonl"
            _convert_csv_to_jsonl(df_csv, jsonl_out)
            candidates_file = jsonl_out
            print(f"Converted {len(df_csv)} rows -> {jsonl_out}")
        
        # Precompute embeddings on custom
        run_step([python_bin, "scripts/precompute_embeddings.py", candidates_file], "Precompute Custom Candidate Embeddings")
        
        # Copy embeddings and mapping files to data/ where subsequent steps load them
        print("Moving custom embeddings and mapping to data/ directory...")
        os.makedirs("data", exist_ok=True)
        shutil.copy2("processed_data/embeddings/precomputed_embeddings.npy", "data/precomputed_embeddings.npy")
        shutil.copy2("processed_data/embeddings/candidate_id_mapping.json", "data/candidate_id_mapping.json")
        
        # Build feature store on custom candidates
        run_step([python_bin, "scripts/build_feature_store.py", "--candidates", candidates_file], "Extract Features (Custom)")
        
        # Run Semantic Retrieval with sample bypass check enabled
        run_step([python_bin, "scripts/run_retrieval.py", "--sample"], "Run Semantic Retrieval (Custom)")

    elif args.mode == "online":
        # Online Mode: Runs on 100 sample candidates for quick validation
        candidates_file = "raw_data/sample_candidates.jsonl"
        
        # Check if precomputed embeddings for the sample pool are already present in data/
        use_cached = False
        if os.path.exists("data/precomputed_embeddings.npy") and os.path.exists("data/candidate_id_mapping.json"):
            try:
                import json
                with open("data/candidate_id_mapping.json", "r") as f_map:
                    cached_ids = json.load(f_map)
                with open(candidates_file, "r", encoding="utf-8-sig") as f_cand:
                    first_line = f_cand.readline()
                    if first_line:
                        first_cand = json.loads(first_line)
                        first_id = first_cand.get("candidate_id")
                        if first_id in cached_ids and len(cached_ids) == 100:
                            use_cached = True
            except Exception:
                pass
                
        if use_cached:
            print("Found matching precomputed embeddings in data/ directory. Skipping CPU vectorization phase...")
        else:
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
