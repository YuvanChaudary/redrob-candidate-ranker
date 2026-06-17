# app.py
"""
Streamlit Web App & Judge Explainability Dashboard.
Provides execution controls, real-time log streaming, and side-by-side candidate comparisons.
"""

import os
import sys
import json
import time
import subprocess
import pandas as pd
import streamlit as st
from typing import Dict, Any, List, Optional

def convert_csv_to_jsonl(df, output_path):
    """
    Intelligently converts a flat CSV of candidate profiles into the structured JSONL schema
    expected by the ranking engine.
    """
    import json
    records = []
    for idx, row in df.iterrows():
        # Handle candidate ID
        cid = str(row.get("candidate_id", f"CAND_9000{idx:03d}"))
        
        # Build nested profile dict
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
                except:
                    profile["years_of_experience"] = 0.0
                break
        
        # Build nested skills list
        skills = []
        for col in ["skills", "skills_list", "profile_skills"]:
            if col in row and pd.notna(row[col]):
                val = str(row[col]).strip()
                if val.startswith("[") and val.endswith("]"):
                    try:
                        skills = json.loads(val)
                    except:
                        pass
                else:
                    skill_names = [s.strip() for s in val.split(",") if s.strip()]
                    for sname in skill_names:
                        skills.append({
                            "name": sname,
                            "proficiency": "intermediate",
                            "duration_months": 12
                        })
                break
                
        # Build career history list
        career_history = []
        for col in ["career_history", "history", "profile_career_history"]:
            if col in row and pd.notna(row[col]):
                val = str(row[col]).strip()
                if val.startswith("[") and val.endswith("]"):
                    try:
                        career_history = json.loads(val)
                    except:
                        pass
                break
        if not career_history and ("current_title" in profile or "current_company" in profile):
            yoe_months = int(profile.get("years_of_experience", 0) * 12)
            career_history.append({
                "title": profile.get("current_title", "Software Engineer"),
                "company": profile.get("current_company", "Acme Corp"),
                "start_date": "2020-01-01",
                "end_date": None,
                "is_current": True,
                "duration_months": max(12, yoe_months)
            })
            
        # Build redrob signals
        signals = {}
        for col in ["redrob_signals", "signals"]:
            if col in row and pd.notna(row[col]):
                val = str(row[col]).strip()
                if val.startswith("{") and val.endswith("}"):
                    try:
                        signals = json.loads(val)
                    except:
                        pass
                break
        if "notice_period_days" not in signals:
            for col in ["notice_period_days", "notice_period", "notice"]:
                if col in row and pd.notna(row[col]):
                    try:
                        signals["notice_period_days"] = int(row[col])
                    except:
                        pass
                    break
            signals.setdefault("notice_period_days", 30)
            
        if "open_to_work_flag" not in signals:
            for col in ["open_to_work_flag", "open_to_work", "otw"]:
                if col in row and pd.notna(row[col]):
                    try:
                        signals["open_to_work_flag"] = bool(row[col])
                    except:
                        pass
                    break
            signals.setdefault("open_to_work_flag", True)
            
        if "recruiter_response_rate" not in signals:
            signals["recruiter_response_rate"] = 1.0
        if "last_active_date" not in signals:
            signals["last_active_date"] = "2026-06-01"
            
        records.append({
            "candidate_id": cid,
            "profile": profile,
            "skills": skills,
            "career_history": career_history,
            "redrob_signals": signals
        })
        
    with open(output_path, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec) + "\n")


# ==============================================================================
# PAGE CONFIGURATION & RICH AESTHETICS
# ==============================================================================
st.set_page_config(
    page_title="Redrob AI Ranker | Antigravity-Ranker",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for premium styling
st.markdown("""
<style>
    /* Gradient headers */
    .gradient-text {
        background: linear-gradient(135deg, #6366f1 0%, #06b6d4 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: 800;
        font-size: 2.2rem;
        margin-bottom: 10px;
    }
    .subtitle-text {
        color: #94a3b8;
        font-size: 1.1rem;
        margin-bottom: 25px;
    }
    /* Cards styling */
    .premium-card {
        background-color: #1e293b;
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 20px;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.2), 0 2px 4px -1px rgba(0, 0, 0, 0.1);
        margin-bottom: 20px;
        color: #f8fafc;
    }
    .metric-card {
        background: #1e293b;
        border-top: 4px solid #6366f1;
        border-left: 1px solid #334155;
        border-right: 1px solid #334155;
        border-bottom: 1px solid #334155;
        border-radius: 8px;
        padding: 15px;
        text-align: center;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.2);
    }
    .metric-card h5 {
        color: #94a3b8 !important;
        margin: 0 0 5px 0 !important;
        font-size: 0.85rem !important;
        font-weight: 600 !important;
        text-transform: uppercase !important;
        letter-spacing: 0.05em !important;
    }
    .metric-card h3 {
        color: #f8fafc !important;
        margin: 0 !important;
        font-size: 1.8rem !important;
        font-weight: 700 !important;
    }
    .explain-card {
        background: #0f172a;
        border-left: 6px solid #06b6d4;
        border-top: 1px solid #1e293b;
        border-right: 1px solid #1e293b;
        border-bottom: 1px solid #1e293b;
        border-radius: 8px;
        padding: 18px;
        margin-bottom: 15px;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
        color: #e2e8f0;
    }
    .explain-card .signal-title {
        color: #06b6d4 !important;
        font-weight: 700 !important;
        font-size: 1.1rem !important;
        margin-bottom: 10px !important;
    }
    .penalty-card {
        background: #270f12;
        border-left: 6px solid #f43f5e;
        border-top: 1px solid #3b1318;
        border-right: 1px solid #3b1318;
        border-bottom: 1px solid #3b1318;
        border-radius: 8px;
        padding: 18px;
        margin-bottom: 15px;
        color: #fda4af;
    }
    .penalty-card .signal-title {
        color: #f43f5e !important;
        font-weight: 700 !important;
        font-size: 1.1rem !important;
        margin-bottom: 10px !important;
    }
</style>
""", unsafe_allow_html=True)


# ==============================================================================
# FILE READ SAFETY WITH RETRY & WINDOWS LOCK HANDLING
# ==============================================================================
def safe_read_file(file_path: str, mode: str = "r", retries: int = 3, delay: float = 0.15) -> str:
    """
    Reads a file with retry logic to avoid race conditions and Windows file locks.
    """
    for attempt in range(retries):
        try:
            if not os.path.exists(file_path):
                time.sleep(delay)
                continue
            with open(file_path, mode, encoding="utf-8" if "b" not in mode else None) as f:
                return f.read()
        except IOError:
            if attempt == retries - 1:
                raise
            time.sleep(delay)
    raise FileNotFoundError(f"Could not read file {file_path} after {retries} attempts.")


# ==============================================================================
# INITIALIZE SESSION STATES
# ==============================================================================
if "process" not in st.session_state:
    st.session_state.process = None
if "logs" not in st.session_state:
    st.session_state.logs = []
if "status" not in st.session_state:
    st.session_state.status = "idle"
if "start_time" not in st.session_state:
    st.session_state.start_time = None
if "elapsed_time" not in st.session_state:
    st.session_state.elapsed_time = 0.0


# ==============================================================================
# SIDEBAR VIEWERS AND SETUP
# ==============================================================================
st.sidebar.image("https://img.icons8.com/nolan/96/artificial-intelligence.png", width=80)
st.sidebar.markdown("### Control Center")

# Ingestion Source Selection
st.sidebar.markdown("#### Candidate Ingestion Source")
source_type = st.sidebar.radio(
    "Select Source:",
    options=["Preloaded Sample Candidates", "Upload Custom Candidates File"],
    index=0
)

custom_candidates_path = None

if source_type == "Upload Custom Candidates File":
    uploaded_file = st.sidebar.file_uploader(
        "Upload file (.jsonl or .csv)",
        type=["jsonl", "csv"],
        help="Upload a candidate JSONL or flat CSV file (<= 100 profiles)."
    )
    if uploaded_file is not None:
        os.makedirs("raw_data", exist_ok=True)
        uploaded_path = "raw_data/uploaded_candidates.jsonl"
        try:
            if uploaded_file.name.endswith(".jsonl"):
                # Write directly
                with open(uploaded_path, "wb") as f:
                    f.write(uploaded_file.getbuffer())
                st.sidebar.success(f"Loaded: `{uploaded_file.name}`")
                custom_candidates_path = uploaded_path
            elif uploaded_file.name.endswith(".csv"):
                # Convert CSV to JSONL
                df_upload = pd.read_csv(uploaded_file)
                convert_csv_to_jsonl(df_upload, uploaded_path)
                st.sidebar.success(f"Converted & Loaded: `{uploaded_file.name}`")
                custom_candidates_path = uploaded_path
        except Exception as e:
            st.sidebar.error(f"Error reading upload: {e}")

# Run Mode Configuration
mode = st.sidebar.selectbox(
    "Pipeline Mode",
    options=["online", "full"],
    index=0,
    format_func=lambda x: "Online (Sample/Fast)" if x == "online" else "Full (100k Candidates/Offline)"
)

if mode == "full":
    st.sidebar.warning("⚠️ Full mode scans the complete database (100k candidates) and may take 1-2 minutes.")
else:
    st.sidebar.info("💡 Online mode processes a sample pool (100 candidates) in < 15 seconds.")

# Expandable Job Description Viewer
st.sidebar.markdown("---")
with st.sidebar.expander("📄 View Job Description"):
    jd_path = "raw_data/job_description.txt"
    if os.path.exists(jd_path):
        try:
            jd_content = safe_read_file(jd_path)
            st.text(jd_content)
        except Exception as e:
            st.error(f"Error reading JD: {e}")
    else:
        st.error("raw_data/job_description.txt not found.")


# ==============================================================================
# HEADER
# ==============================================================================
st.markdown('<div class="gradient-text">Redrob AI Ranker</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle-text">CPU-Optimized Hybrid Semantic Candidate Ranker & Explainability Engine (Phases 1–8)</div>', unsafe_allow_html=True)


# ==============================================================================
# SYSTEM RUN CONTROLS
# ==============================================================================
col_ctrl1, col_ctrl2 = st.columns([1, 1])

with col_ctrl1:
    st.markdown("### Execution Controls")
    
    # Run Pipeline Button
    if st.button("🚀 Run Pipeline", use_container_width=True):
        # 1. Kill old process if active
        if st.session_state.process is not None and st.session_state.process.poll() is None:
            st.session_state.process.terminate()
            time.sleep(0.5)
            if st.session_state.process.poll() is None:
                st.session_state.process.kill()
                
        # 2. Reset logs and timestamps
        st.session_state.logs = []
        st.session_state.start_time = time.time()
        st.session_state.elapsed_time = 0.0
        st.session_state.status = "running"
        
        # 3. Spawn Subprocess securely (shell=False, universal_newlines=True)
        try:
            python_bin = sys.executable
            if custom_candidates_path is not None:
                cmd = [python_bin, "run_pipeline.py", "--candidates", custom_candidates_path]
            else:
                cmd = [python_bin, "run_pipeline.py", "--mode", mode]
            
            # Configure CPU threads dynamically based on cores for fast pipeline execution
            import multiprocessing
            cores = str(max(1, multiprocessing.cpu_count() - 1))
            env = os.environ.copy()
            env["OMP_NUM_THREADS"] = cores
            env["MKL_NUM_THREADS"] = cores
            env["OPENBLAS_NUM_THREADS"] = cores
            env["VECLIB_MAXIMUM_THREADS"] = cores
            env["NUMEXPR_NUM_THREADS"] = cores
            env["TOKENIZERS_PARALLELISM"] = "false"
            
            st.session_state.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True,
                env=env
            )
        except Exception as e:
            st.error(f"Failed to start pipeline: {e}")
            st.session_state.status = "failed"
            st.session_state.process = None

    # Kill Pipeline Button
    if st.button("🛑 Kill Pipeline", use_container_width=True):
        if st.session_state.process is not None:
            st.session_state.process.terminate()
            time.sleep(0.5)
            if st.session_state.process.poll() is None:
                st.session_state.process.kill()
            st.session_state.status = "failed"
            st.session_state.process = None
            st.session_state.logs.append("⚠️ Pipeline execution terminated by user.")
            st.warning("Pipeline run terminated.")

with col_ctrl2:
    st.markdown("### Engine Status")
    if st.session_state.status == "running":
        st.markdown("<h4 style='color: #eab308;'>🟡 Running Pipeline...</h4>", unsafe_allow_html=True)
        st.info("Logs are streaming in real-time below.")
    elif st.session_state.status == "completed":
        st.markdown("<h4 style='color: #22c55e;'>🟢 Completed Successfully</h4>", unsafe_allow_html=True)
        st.success(f"Execution finished in {st.session_state.elapsed_time:.2f} seconds.")
    elif st.session_state.status == "failed":
        st.markdown("<h4 style='color: #ef4444;'>🔴 Failed / Terminated</h4>", unsafe_allow_html=True)
    else:
        st.markdown("<h4>⚪ Idle (Awaiting Run)</h4>", unsafe_allow_html=True)


# ==============================================================================
# LIVE STREAMING LOG WINDOW
# ==============================================================================
st.markdown("### Live Pipeline Output")
log_box = st.empty()

# Stream logs if running
if st.session_state.status == "running" and st.session_state.process is not None:
    process = st.session_state.process
    
    # Read line-by-line in a non-blocking stream
    for line in iter(process.stdout.readline, ""):
        st.session_state.logs.append(line.rstrip())
        # Update live log box
        log_box.code("\n".join(st.session_state.logs[-35:]))
        
    # Flush remaining buffer once more before rendering completes
    process.wait()
    remaining_out, _ = process.communicate()
    if remaining_out:
        for line in remaining_out.splitlines():
            st.session_state.logs.append(line.rstrip())
            
    # Set final state
    st.session_state.elapsed_time = time.time() - st.session_state.start_time
    if process.returncode == 0:
        st.session_state.status = "completed"
    else:
        st.session_state.status = "failed"
        
    st.session_state.process = None
    st.rerun()

# Persist output console when not running
if st.session_state.logs:
    log_box.code("\n".join(st.session_state.logs[-35:]))
else:
    log_box.info("Awaiting pipeline trigger. Click 'Run Pipeline' to begin.")


# ==============================================================================
# RESULTS & SUBMISSION PREVIEW
# ==============================================================================
st.markdown("---")
st.markdown("### Submission Summary & Validation Results")

report_path = "reports/submission_report.json"
csv_path = "data/submission/team_submission.csv"
reasoning_path = "data/reasoning/candidate_reasoning.jsonl"

if not os.path.exists(report_path) or not os.path.exists(csv_path):
    st.info("💡 Final submission artifacts are not loaded. Run the pipeline to generate outputs.")
else:
    # 1. File Safety Reader
    try:
        report_text = safe_read_file(report_path)
        report_data = json.loads(report_text)
        
        # Load CSV
        csv_text = safe_read_file(csv_path)
        df_submission = pd.read_csv(csv_path)
    except Exception as e:
        st.error(f"Error loading final submission artifacts: {e}")
        st.stop()

    # 2. Render Metrics Cards
    col_m1, col_m2, col_m3, col_m4 = st.columns(4)
    with col_m1:
        st.markdown(f'<div class="metric-card"><h5>Export Count</h5><h3>{report_data.get("total_candidates_exported")}</h3></div>', unsafe_allow_html=True)
    with col_m2:
        st.markdown(f'<div class="metric-card"><h5>Top Score</h5><h3>{report_data.get("top_score"):.6f}</h3></div>', unsafe_allow_html=True)
    with col_m3:
        st.markdown(f'<div class="metric-card"><h5>Duplicate Count</h5><h3>{report_data.get("duplicate_check")}</h3></div>', unsafe_allow_html=True)
    with col_m4:
        val_status = report_data.get("schema_validation")
        color = "#22c55e" if val_status == "PASSED" else "#ef4444"
        st.markdown(f'<div class="metric-card" style="border-top-color: {color};"><h5>Validation Status</h5><h3 style="color: {color};">{val_status}</h3></div>', unsafe_allow_html=True)

    # 3. CSV Actions & Data Display
    st.markdown("#### Final Submission Preview")
    st.dataframe(df_submission, use_container_width=True, hide_index=True)
    
    st.download_button(
        label="📥 Download Submission CSV",
        data=csv_text,
        file_name="team_submission.csv",
        mime="text/csv",
        use_container_width=True
    )


    # ==============================================================================
    # EXPLAINABILITY LAYER & SIDE-BY-SIDE COMPARISON (PHASE 10)
    # ==============================================================================
    st.markdown("---")
    st.markdown("### 🧠 Judge Explainability & Side-by-Side Comparison")
    
    # Load candidate reasons from JSONL
    reasons_dict = {}
    if os.path.exists(reasoning_path):
        try:
            reasons_content = safe_read_file(reasoning_path)
            for line in reasons_content.splitlines():
                if line.strip():
                    rec = json.loads(line)
                    reasons_dict[rec["candidate_id"]] = rec
        except Exception as e:
            st.error(f"Error loading explainability mappings: {e}")
            
    # Tab 1: Single Candidate Details, Tab 2: Side-by-Side Comparisons
    tab_single, tab_compare = st.tabs(["🔍 Candidate Details Card", "📊 Side-by-Side Comparison Mode"])
    
    with tab_single:
        selected_id = st.selectbox(
            "Select Candidate to Profile:",
            options=df_submission["candidate_id"].tolist()
        )
        
        if selected_id and selected_id in reasons_dict:
            c_data = reasons_dict[selected_id]
            st.markdown(f"#### Explanatory Profile Card: `{selected_id}`")
            
            # Metric mapping from CSV
            cand_row = df_submission[df_submission["candidate_id"] == selected_id].iloc[0]
            
            col_card1, col_card2 = st.columns([1, 1])
            with col_card1:
                st.markdown(f"**Final Rank**: `{cand_row['rank']}`")
                st.markdown(f"**Normalized Score**: `{c_data.get('final_rank_score'):.6f}`")
                st.markdown(f"**Factual Summary**: *\"{c_data.get('final_summary')}\"*")
                
            with col_card2:
                # Positive Match Signals
                st.markdown('<div class="explain-card">', unsafe_allow_html=True)
                st.markdown('<div class="signal-title">Primary Match Reasons</div>', unsafe_allow_html=True)
                reasons = c_data.get("reasoning", {}).get("primary_match_reasons", [])
                if reasons:
                    for r in reasons:
                        st.markdown(f"- {r}")
                else:
                    st.write("No strong priority match reasons detected.")
                st.markdown('</div>', unsafe_allow_html=True)
                
            col_card3, col_card4 = st.columns([1, 1])
            with col_card3:
                # Career / Mindset Flags
                st.markdown('<div class="explain-card" style="border-left-color: #22c55e;">', unsafe_allow_html=True)
                st.markdown('<div class="signal-title" style="color: #15803d;">Positive Core Signals</div>', unsafe_allow_html=True)
                pos = c_data.get("reasoning", {}).get("positive_signals", [])
                if pos:
                    for p in pos:
                        st.markdown(f"- {p}")
                else:
                    st.write("None.")
                st.markdown('</div>', unsafe_allow_html=True)
                
            with col_card4:
                # Penalties
                st.markdown('<div class="penalty-card">', unsafe_allow_html=True)
                st.markdown('<div class="signal-title" style="color: #b91c1c;">Risk Flags / Penalties</div>', unsafe_allow_html=True)
                negs = c_data.get("reasoning", {}).get("negative_signals", [])
                if negs:
                    for n in negs:
                        st.markdown(f"- {n}")
                else:
                    st.markdown("<span style='color: #15803d;'>No active risk flags. Profile is clean.</span>", unsafe_allow_html=True)
                st.markdown('</div>', unsafe_allow_html=True)

    with tab_compare:
        compare_ids = st.multiselect(
            "Select 2 or 3 Candidates to Compare:",
            options=df_submission["candidate_id"].tolist(),
            max_selections=3
        )
        
        if len(compare_ids) < 2:
            st.info("Select at least 2 candidates from the dropdown list to compare.")
        else:
            col_comp_list = st.columns(len(compare_ids))
            
            for idx, c_id in enumerate(compare_ids):
                with col_comp_list[idx]:
                    if c_id in reasons_dict:
                        c_data = reasons_dict[c_id]
                        cand_row = df_submission[df_submission["candidate_id"] == c_id].iloc[0]
                        
                        st.markdown(f"### Candidate `{c_id}`")
                        st.markdown(f"**Rank**: `{cand_row['rank']}` | **Score**: `{c_data.get('final_rank_score'):.6f}`")
                        st.markdown("---")
                        
                        # Summary
                        st.markdown("**Summary**:")
                        st.caption(f"\"{c_data.get('final_summary')}\"")
                        
                        # Reasons
                        st.markdown("**Match Reasons**:")
                        reasons = c_data.get("reasoning", {}).get("primary_match_reasons", [])
                        for r in reasons[:3]:
                            st.markdown(f"- {r}")
                            
                        # Mindset
                        st.markdown("**Core Signals**:")
                        pos = c_data.get("reasoning", {}).get("positive_signals", [])
                        if pos:
                            for p in pos:
                                st.markdown(f"- {p}")
                        else:
                            st.caption("None.")
                            
                        # Risks
                        st.markdown("**Risk Indicators**:")
                        negs = c_data.get("reasoning", {}).get("negative_signals", [])
                        if negs:
                            for n in negs:
                                st.markdown(f"- <span style='color: #b91c1c;'>{n}</span>", unsafe_allow_html=True)
                        else:
                            st.markdown("<span style='color: #15803d;'>Clean Profile</span>", unsafe_allow_html=True)
