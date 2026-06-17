# Redrob AI Ranker - Project Structure Documentation

This document describes the structure and the specific purpose of each file and directory in the `redrob_ai_ranker` repository.

---

## 📁 Root Directory

* **[rank.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/rank.py)**: The main, unified CLI entry point for candidate discovery, filtering, scoring, and ranking. It loads configurations, retrieves candidates semantically, runs Stage 1 heuristic filters, calculates final scores, generates explanations, and formats the output into a compliant CSV submission.
* **[run_pipeline.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/run_pipeline.py)**: The pipeline orchestrator script that runs all steps of the candidate ingestion, retrieval, ranking, and validation pipeline in sequence. It supports two modes: `--mode online` (runs on a 100-candidate sample for validation) and `--mode full` (runs on the full 100,000 candidate database).
* **[app.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/app.py)**: A Streamlit-based web dashboard designed for judges. It provides real-time pipeline execution controls, log streaming, and explainability tabs (including details cards and side-by-side comparisons of candidates' scores, matching signals, and honeypot risk checks).
* **[Dockerfile](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/Dockerfile)**: Docker container configuration for a lightweight, CPU-optimized deployment. It copies dependencies and sets deterministic environment variables (like `PYTHONHASHSEED=42`) to guarantee cross-platform reproducibility.
* **[requirements.txt](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/requirements.txt)**: Specifies package dependencies optimized for CPU execution, forcing CPU wheels for PyTorch to prevent unnecessary GPU drivers overhead.
* **[pyproject.toml](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/pyproject.toml)**: System configuration file outlining project metadata, packaging, and formatting tool requirements.
* **[submission_metadata.yaml](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/submission_metadata.yaml)**: YAML file containing mandatory hackathon portal registration fields (team name, contact info, GitHub URL, compute summary, and original work declarations).
* **[README.md](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/README.md)**: Architectural documentation containing setup instructions, execution guides, and reproducibility details.
* **[.gitignore](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/.gitignore)**: Tells git which files and folders to ignore (such as python virtual environments, caches, raw data files, and temporary outputs).

---

## 📁 configs/

This directory contains the configurations, parameters, and taxonomies that govern the matching and scoring logic:

* **[scoring_config.yaml](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/configs/scoring_config.yaml)**: Defines the weights for primary scoring components (title, semantic similarity, company quality, and YoE range), availability multipliers (notice periods, inactivity decays), and formatting rules.
* **[ranking_weights.yaml](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/configs/ranking_weights.yaml)**: Holds specific signal weights used by the Phase 5 Intelligent Ranking Engine.
* **[honeypot_rules.yaml](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/configs/honeypot_rules.yaml)**: Holds thresholds and risk weights for logical traps detection (such as expert skills with zero months and overlapping roles).
* **[company_weights.yaml](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/configs/company_weights.yaml)**: Taxonomy lists mapping Tier 1 and Tier 2 product companies, AI companies, and IT consulting/service firms.
* **[location_weights.yaml](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/configs/location_weights.yaml)**: Mapping for target cities, Tier 1 hubs, and geographic spell check normalization rules.
* **[jd_taxonomy.yaml](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/configs/jd_taxonomy.yaml)**: Key domain categorizations used to scan and identify technical skills in the Job Description.
* **[title_taxonomy.yaml](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/configs/title_taxonomy.yaml)**: Standardization rules that map candidate job titles to specific engineering categories.
* **[reasoning_templates.yaml](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/configs/reasoning_templates.yaml)**: Defines sentences structures used by the reasoning module to compile factual explanations.

---

## 📁 src/

Contains the modular Python packages and core classes divided by responsibility:

### ⚙️ src/ingestion/
* **[candidate_loader.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/ingestion/candidate_loader.py)**: Implements a memory-efficient python generator that streams candidate profiles line-by-line to prevent RAM overflow.
* **[jd_loader.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/ingestion/jd_loader.py)**: Helper to read raw job description files.

### ⚙️ src/jd/
* **[jd_profile_builder.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/jd/jd_profile_builder.py)**, **[jd_parser.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/jd/jd_parser.py)**: Extracts structured parameters from raw job descriptions.
* **[skill_extractor.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/jd/skill_extractor.py)**, **[title_extractor.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/jd/title_extractor.py)**, **[location_extractor.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/jd/location_extractor.py)**, **[company_signal_extractor.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/jd/company_signal_extractor.py)**, **[evaluation_signal_extractor.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/jd/evaluation_signal_extractor.py)**, **[behavioral_signal_extractor.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/jd/behavioral_signal_extractor.py)**: Targeted regex and substring extractors to identify job details.
* **[schemas.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/jd/schemas.py)**: Schema templates for the parsed JD attributes.

### ⚙️ src/retrieval/
* **[semantic_retriever.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/retrieval/semantic_retriever.py)**: Runs vector dot product matrix multiplications to retrieve candidates sorted by cosine similarity.
* **[retrieval_engine.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/retrieval/retrieval_engine.py)**: Orchestrates retrieval filters and formats outputs into dataframes.
* **[schemas.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/retrieval/schemas.py)**: Schema checks for retrieval outputs.

### ⚙️ src/features/
* **[feature_builder.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/features/feature_builder.py)**: Extracts structured signals (such as employment duration, role transitions, and connection scales) from raw profiles.
* **[honeypot_features.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/features/honeypot_features.py)**: Computes risk factors and identifies synthetic honeypot patterns (overlapping roles, chronology anomalies, skill inflation).
* **[title_classifier.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/features/title_classifier.py)**: Normalizes job titles into taxonomic classifications.
* **[company_mapper.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/features/company_mapper.py)**: Maps companies from career histories to structured tiers.
* **[location_mapper.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/features/location_mapper.py)**: Matches self-reported locations against target cities.

### ⚙️ src/ranking/
* **[stage1_filters.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/ranking/stage1_filters.py)**: Implements Stage 1 filters that discard anomalous candidates before feature scoring (e.g. chronological errors, consulting-only service backgrounds).
* **[final_ranker.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/ranking/final_ranker.py)**: Applies scoring rules, notice multipliers, and inactivity decays to assign final scores.
* **[signal_calculator.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/ranking/signal_calculator.py)**: Calculates normalized signals (from 0.0 to 1.0) using attributes parsed from the Parquet feature store.
* **[ranking_engine.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/ranking/ranking_engine.py)**, **[ranking_schemas.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/ranking/ranking_schemas.py)**: Wrappers managing ranking executions.

### ⚙️ src/reasoning/
* **[reasoning_generator.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/reasoning/reasoning_generator.py)**: Formulates concise, factual two-sentence explanations based on candidate profile attributes.
* **[reasoning_builder.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/reasoning/reasoning_builder.py)**, **[reasoning_engine.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/reasoning/reasoning_engine.py)**, **[signal_interpreter.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/reasoning/signal_interpreter.py)**: Assembles summary blocks and formats reasoning profiles.

### ⚙️ src/submission/
* **[submission_builder.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/submission/submission_builder.py)**: Merges scores and reasoning summaries, rounds values to 6 decimal places, applies a stable mergesort (alphabetical ID tie-breaking), and slices the top 100 results.
* **[export_formatter.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/submission/export_formatter.py)**: Enforces CSV columns and format constraints.
* **[submission_report_generator.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/submission/submission_report_generator.py)**: Outputs statistics files for submission metrics.
* **[submission_schema_validator.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/submission/submission_schema_validator.py)**: Verifies file headers and row structures.

### ⚙️ src/validation/
* **[submission_validator.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/src/validation/submission_validator.py)**: Custom validation checks (row counts, columns, non-increasing sorting order, and valid ID existence) matching Redrob's Stage 1 specifications.

---

## 📁 scripts/

This directory contains runtime execution scripts used to build features and run the pipeline:

* **[build_jd_profile.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/scripts/build_jd_profile.py)**: Reads `raw_data/job_description.txt` and writes a structured taxonomy representation to `processed_data/jd/jd_profile.json`.
* **[embed_job_description.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/scripts/embed_job_description.py)**: Vectorizes the parsed job description using the BGE model and saves it as `processed_data/jd/jd_embedding.npy`.
* **[precompute_embeddings.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/scripts/precompute_embeddings.py)**: Streams the input JSONL file, constructs profile descriptions, embeds them in batches, and exports `precomputed_embeddings.npy` and `candidate_id_mapping.json`.
* **[detect_honeypots.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/scripts/detect_honeypots.py)**: Scans candidates for synthetic logical honeypots, saving boolean validation indices to `processed_data/features/honeypot_flags.parquet`.
* **[build_feature_store.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/scripts/build_feature_store.py)**: Extracts structured career and engagement features, saving them to `processed_data/features/candidate_features.parquet` under Snappy compression.
* **[run_retrieval.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/scripts/run_retrieval.py)**: Performs semantic dot-product retrieval against the embedding matrix and saves top matches to `data/retrieval/retrieved_candidates.parquet`.
* **[run_ranking.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/scripts/run_ranking.py)**: Computes feature weights and scores candidate subsets, outputting Parquet records.
* **[run_reasoning.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/scripts/run_reasoning.py)**: Generates deterministic reasoning text files.
* **[run_submission.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/scripts/run_submission.py)**: Combines rankings and reasonings, formats the output, and exports the final submission to `data/submission/team_submission.csv`.
* **[evaluate_local.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/scripts/evaluate_local.py)**: Reviews the output CSV, printing summaries of score distributions, experience ranges, and honeypot rates.
* **[validate_pipeline.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/scripts/validate_pipeline.py)**: Diagnostic tool that verifies the directory tree, config files, and executes the entire pipeline end-to-end on sample data to confirm reproduction compliance.
* **[test_jd_parser.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/scripts/test_jd_parser.py)**: Unit test for validation of the job description parser.

---

## 📁 raw_data/

Contains the raw databases, schema definitions, and validators:

* **[candidates.jsonl](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/raw_data/candidates.jsonl)**: The full candidate profile database containing 100,000 JSON records.
* **[sample_candidates.jsonl](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/raw_data/sample_candidates.jsonl)**: A smaller, 100-candidate subset used for local verification and pipeline test runs.
* **[candidate_schema.json](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/raw_data/candidate_schema.json)**: JSON schema definition defining candidate record structures.
* **[job_description.txt](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/raw_data/job_description.txt)**: Stated job specifications for AI, Retrieval, and Recommendation engineering.
* **[sample_submission.csv](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/raw_data/sample_submission.csv)**: Reference submission file showing formatting requirements.
* **[validate_submission.py](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/raw_data/validate_submission.py)**: Redrob official format validation utility script.
* **[submission_metadata_template.yaml](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/raw_data/submission_metadata_template.yaml)**: Template configuration for portal registry info.

---

## 📁 docs/

General documentation detailing strategies and guidelines:

* **[architecture.md](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/docs/architecture.md)**: Architectural documentation explaining the pipeline flow.
* **[interview_notes.md](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/docs/interview_notes.md)**: Preparation guidelines for the Stage 5 interview panel.
* **[retrieval_strategy.md](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/docs/retrieval_strategy.md)**: Details the design of retrieval scopes and thresholds.
* **[scoring_strategy.md](file:///e:/RedRob%20Job%20Hackathon/redrob_ai_ranker/docs/scoring_strategy.md)**: Details weight scales and heuristics multipliers.
