# Redrob AI Ranker - Execution Procedure

This guide provides step-by-step instructions to set up the environment, run the candidate ranking engine, launch the Streamlit explainability dashboard, and execute the Docker containerized sandbox.

---

## 🛠️ Prerequisites
Before starting, ensure you have the following installed on your machine:
1. **Python 3.11+** (recommended)
2. **Git** (for cloning code)
3. **Docker Desktop** (if you want to run containerized sandbox builds; ensure the Docker service is running)

---

## 💻 Section 1: Local CLI & Backend Execution

Follow these steps to run the python-based backend engine.

### Step 1: Initialize Virtual Environment
Create a clean virtual environment to isolate dependencies. If using the Windows Store version of Python, standard `python -m venv` may fail with file copy errors. We recommend using **`uv venv`** which is extremely fast and bypasses this Windows bug:
```cmd
# Navigate to the repository root directory
cd e:\RedRob Job Hackathon\redrob_ai_ranker

# Option A: Create a virtual environment using uv (Recommended - bypasses Windows Store bugs)
uv venv

# Option B: Standard Python fallback
python -m venv .venv

# Activate the virtual environment on Windows
.venv\Scripts\activate
```

### Step 2: Install Dependencies
Install the CPU-optimized PyTorch wheels and package requirements:
```cmd
# Upgrade pip to latest version
pip install --upgrade pip

# Install project dependencies
pip install -r requirements.txt
```
*(Optionally, if `uv` is installed, you can use `uv pip install -r requirements.txt` for 10x faster installations)*.

### Step 3: Run the Pipeline Validator (Diagnostic Verification)
Execute the end-to-end validator to confirm all files, directory trees, configs, model downloads, and pipeline stages run successfully:
```cmd
python scripts/validate_pipeline.py
```
This script automatically runs the following pipeline stages on the `sample_candidates.jsonl` dataset:
1. Builds the job description taxonomy profile.
2. Vectorizes the job description.
3. Streams and computes embeddings for sample candidates.
4. Performs logical honeypot scans.
5. Computes features and ranks candidates.
6. Assesses the output CSV compliance against official constraints.

### Step 4: Run the Standalone CLI Ranker (`rank.py`)
To rank candidates directly from a JSONL file:
```cmd
python rank.py --candidates raw_data/sample_candidates.jsonl --out outputs/submissions/final_submission.csv
```
Options:
- `--candidates`: Path to the candidate profile JSONL database.
- `--jd`: Path to the job description text file (default: `raw_data/job_description.txt`).
- `--out`: Path to write the final CSV submission records.

---

## 📊 Section 2: Streamlit Interactive Explainability Dashboard

The Streamlit dashboard allows you to run the pipeline, view streaming execution logs, download the output CSV, inspect positive/negative candidate signals, and compare candidates side-by-side.

### Step 1: Start Streamlit
From your terminal (with the virtual environment activated), run:
```cmd
streamlit run app.py
```

### Step 2: Access the App
Open your web browser and navigate to:
```text
http://localhost:8501
```

### Step 3: UI Features
- **Control Center (Sidebar)**: Toggle between online/full modes or upload your own custom candidate JSONL/CSV file.
- **Run Pipeline**: Click the button to watch real-time console log streams.
- **Results Preview**: View/Download the compliant CSV output.
- **Explainability Tab**: View detail cards containing primary matching signals and honeypot penalty alerts.
- **Side-by-Side Comparison**: Select 2 or 3 candidates to compare their summary blocks, constraints, and risk scores side-by-side.

---

## 🐳 Section 3: Docker Sandbox Execution

Follow these steps to build and run the pipeline inside a lightweight, CPU-optimized container environment.

### Step 1: Build the Docker Image
*Ensure Docker Desktop is running in the background before executing these commands.*
```cmd
docker build -t redrob-ranker .
```

### Step 2: Run the Container (Mounting Outputs)
Run the container to execute the online pipeline run. We mount the host's `outputs` folder to capture the final CSV output:
```cmd
docker run --rm -v "%cd%/outputs:/app/outputs" redrob-ranker
```
*Note for PowerShell users: Replace `%cd%` with `${PWD}`:*
```powershell
docker run --rm -v "${PWD}/outputs:/app/outputs" redrob-ranker
```

The container will:
1. Boot using the lightweight Python-slim base image.
2. Set deterministic seeding environment flags.
3. Run `run_pipeline.py` in online mode.
4. Export the final compliant CSV to `outputs/submissions/final_submission.csv` on your host PC.

---

## ⚡ Performance and Execution Speed Notes

### 1. Why is the First Run Slow?
The pipeline uses the high-performance **`BAAI/bge-large-en-v1.5`** transformer model (approx. **1.34 GB** of model weights). 
- **First-time Run**: The system must download the weights from Hugging Face. Depending on your internet bandwidth, this initial download can take **2 to 5+ minutes**.
- **Subsequent Runs**: Once the model is cached locally on your machine (stored under `~/.cache/huggingface`), it loads in **less than 3 seconds**, and the entire 100-candidate online pipeline executes in **under 15 seconds**.

### 2. Docker Execution Performance
By default, Docker containers have ephemeral file systems, which would cause them to re-download the 1.34 GB model on *every run*. 
- To fix this, we modified the `Dockerfile` to download and cache the model weights during the **`docker build`** stage.
- **Docker Build** (takes 2–5 minutes) downloads the weights and bakes them directly into the container image.
- **Docker Run** (instantly starts offline) uses the baked weights to load the model and complete the entire candidate matching and ranking pipeline in **under 10 seconds**!
