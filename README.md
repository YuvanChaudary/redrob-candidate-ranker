# Redrob Candidate Discovery & Ranking Engine

A production-grade, reproducible candidate discovery, retrieval, and ranking pipeline engineered for the Redrob Job Hackathon. The system retrieves, filters, scores, and ranks professional profiles matching the requirements of AI, Retrieval, Ranking, and Recommendation Systems engineering roles.

---

## Technical Architecture Overview

The pipeline implements a **Hybrid Multi-Stage Retrieval & Ranking** pattern:

```mermaid
graph TD
    A[candidates.jsonl] --> B(Stage A: Semantic Recall)
    B -->|Top 1000 candidates| C(Stage 1 Rules & Filters)
    C -->|Filter chronology/YoE/marketing traps| D(Stage B: Feature Extraction)
    D --> E(Weighted Scoring Model)
    E --> F(Deterministic Mergesort & Tie-breaking)
    F -->|Top 100 Slice| G(Factual Reasoning Generator)
    G --> H[final_submission.csv]
```

1. **Stage A: Semantic Recall (Vector Search)**: Filters down a 100,000 candidate dataset to the Top 1,000 matches via cosine similarity computed against high-density embeddings generated using `BAAI/bge-large-en-v1.5`.
2. **Stage 1 Filtering**: Discards logical anomalies, empty profiles, consulting-only profiles, and synthetic marketing honeypots.
3. **Stage B: Feature Store**: Extracts location alignment, company quality (product vs services tiers), startup experience, profile completeness, connections, endorsements, activity, and notice periods.
4. **Intelligent Scoring**: Computes a linear combination of semantic, domain-specific, and behavioral weights.
5. **Stable Sort & Tie-Breaking**: Enforces absolute determinism across sandboxes via stable mergesort and alphabetical candidate ID tie-breaking.
6. **Reasoning Synthesis**: Produces factual, non-templated two-sentence rationales showing JD alignment.

---

## Repository Structure

```text
├── configs/                     # YAML configuration files
│   ├── company_weights.yaml     # Weights for company tiers & consulting firms
│   ├── honeypot_rules.yaml      # Anomalous checks & score penalties
│   ├── jd_taxonomy.yaml         # Skill categorization rules
│   ├── location_weights.yaml    # Relocation and city multipliers
│   ├── ranking_weights.yaml     # Feature weights for scoring
│   ├── reasoning_templates.yaml # Templates for sentence generators
│   └── title_taxonomy.yaml      # Title classification maps
├── data/                        # Sandbox input/output precomputed matrices
│   ├── precomputed_embeddings.npy  # Vector space matrix
│   └── candidate_id_mapping.json   # Index-to-candidate ID mapping
├── docs/                        # Architectural strategies and notes
├── outputs/                     # Generated outputs & submissions
│   └── submissions/
│       └── final_submission.csv # Final submission file
├── raw_data/                    # Raw candidate dataset & schemas
├── src/                         # Source modules
│   ├── ingestion/               # JSONL streaming and file loading
│   ├── retrieval/               # Semantic search logic
│   ├── features/                # Feature builders and mappers
│   ├── ranking/                 # Filters and final score calculators
│   ├── reasoning/               # Context-aware text synthesis
│   ├── submission/              # CSV packaging and validation wrappers
│   └── validation/              # Format checks
├── Dockerfile                   # Stage 3 Sandbox Containerization
├── pyproject.toml               # Python project configuration
├── requirements.txt             # CPU-optimized dependency specifications
├── run_pipeline.py              # End-to-End Orchestrator script
└── rank.py                      # Unified CLI entry point
```

---

## Installation & Setup

### Local Setup (Virtual Environment)

1. **Clone the Repository**:
   ```bash
   git clone <repository_url>
   cd redrob_ai_ranker
   ```

2. **Initialize Virtual Environment & Install Dependencies**:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

---

## Execution Guide

### 1. Run the End-to-End Orchestrator

The `run_pipeline.py` script orchestrates the build steps. It supports two execution modes:

* **Online Mode (Default / Sample Candidate Run)**:
  Runs the pipeline using the 100 sample candidates for quick validation:
  ```bash
  python run_pipeline.py --mode online
  ```

* **Full Mode (Production Database Run)**:
  Runs the pipeline using the full 100k candidate database (requires full precomputed embedding binaries in the `data/` folder):
  ```bash
  python run_pipeline.py --mode full
  ```

### 2. Standalone CLI Run (`rank.py`)

To run candidate discovery and ranking directly on a candidate file:

```bash
python rank.py --candidates raw_data/sample_candidates.jsonl --out outputs/submissions/test_sample_submission.csv
```

---

## Docker Sandbox Execution

The project is fully dockerized to support offline, resource-constrained evaluation in Stage 3:

1. **Build the Docker Image**:
   ```bash
   docker build -t redrob-ranker .
   ```

2. **Run the Container (Mounting Outputs Directory)**:
   ```bash
   docker run --rm -v "${PWD}/outputs:/app/outputs" redrob-ranker
   ```

The container defaults to `--mode online`, generating `outputs/submissions/final_submission.csv` on the sample candidate dataset.

---

## Reproducibility & Compliance Specifications

* **Stable Ordering**: Scores are rounded to exactly `6` decimal places to prevent float representation changes across OS hardware. Ties are broken alphabetically by `candidate_id`.
* **Deterministic Seeds**: Random seeds are hardcoded (`seed=42`) across NumPy/PyTorch libraries.
* **Deterministic Environment**: The environment forces single-threading (`OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`) and locks the Python hash seed (`PYTHONHASHSEED=42`).
* **Line Terminators**: File exports use strict unix line endings (`\n`) to maintain identical checksums regardless of checkout platform.
