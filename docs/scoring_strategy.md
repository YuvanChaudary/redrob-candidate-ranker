# Scoring Strategy Documentation

This document explains the candidate scoring model, weight allocations, and behavioral multipliers used in the `redrob_ai_ranker` pipeline.

## Scoring Formula Breakdown

Candidates are scored out of a base score of 100 points, followed by behavioral multipliers.

### 1. Base Score Components (100 Points Max)

*   **Title Alignment (Max 40 Points):** Current title matching. Tier-1 titles like *Senior AI Engineer*, *NLP Engineer*, and *Machine Learning Engineer* get the full 40 points. Tier-2 titles (ML Engineer, Data Scientist) get 30 points. Software/Backend titles get 10-20 points.
*   **Semantic Similarity (Max 30 Points):** Cosine similarity between candidate career profiles and the job description, computed using the `BAAI/bge-large-en-v1.5` embeddings.
*   **Product Company Quality (Max 15 Points):** Detects historical target companies. Tier-1 product firms (Google, Meta, Amazon, Microsoft) receive the full 15 points. Tier-2 and AI-focused startups (Flipkart, Swiggy, Sarvam AI) receive 9 points. Service consulting firms (TCS, Wipro, Accenture) receive 0 points (and are filtered out if they are the candidate's only history).
*   **Experience Fit (Max 15 Points):** Highly aligned to the job description requirement of a founding team member (typically 6-8 YoE). Profiles with 6.0 to 8.9 YoE receive 15 points. Profiles with 5.0 to 5.9 YoE or 9.0 to 9.9 YoE receive 10 points.

### 2. Behavioral Multipliers

*   **Notice Period Multiplier:**
    *   $\le 30$ days: **1.0x**
    *   31-60 days: **0.7x**
    *   61-90 days: **0.4x**
    *   $> 90$ days: **0.0x** (effectively disqualifying candidates with long notice periods)
*   **Availability Decay:**
    *   If a candidate has been inactive for $> 180$ days and has a recruiter response rate of $< 15\%$, a decay multiplier of **0.1x** is applied to avoid low-intent candidates.
*   **Open To Work Boost:**
    *   Candidates with `open_to_work_flag == True` receive a **1.05x** multiplier (5% boost) to reward immediate availability and high intent.
