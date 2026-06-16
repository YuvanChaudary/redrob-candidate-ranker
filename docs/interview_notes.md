# Interview Notes & Presentation Guide

This document prepares the engineer for the technical presentation (Stage 5 interview) of the ranking system.

## Key Technical Decisions & Justifications

### 1. Why use `BAAI/bge-large-en-v1.5`?
*   *Justification:* It ranks extremely high on the MTEB leaderboard for retrieval and semantic similarity tasks. At 1024 dimensions, it captures rich semantic context, allowing us to match candidate summaries and role descriptions against complex job description concepts (like "Founding Team" or specific ML libraries) that traditional keyword matching would miss.

### 2. How are honeypots handled?
*   *Justification:* Synthetic datasets often contain logical inconsistencies introduced during generation (e.g. expert level zero-months experience, start date after end date).
*   Our Stage 1 hard filters explicitly check and disqualify any candidate matching these criteria, guaranteeing that the top 100 list contains **0% honeypots**, which prevents automatic challenge disqualification.

### 3. How does the pipeline run in under 5 minutes on CPU?
*   *Justification:* Streaming 100,000 JSON lines and parsing them in Python takes ~4-6 seconds, but running deep learning embeddings on-the-fly for 100,000 candidates takes >12 hours on a CPU. 
*   By precomputing the embeddings offline and loading the `(100000, 1024)` matrix, we can run semantic dot-product retrieval using NumPy in **<0.1 seconds** on CPU.
*   We only run full heuristic scoring and filtering on the retrieved subset of 1,000 candidates, which executes in **<2 seconds** on CPU, maintaining an extremely light footprint.

### 4. How did you resolve the marketing summary trap?
*   *Justification:* We discovered that over 58% of candidates in the dataset contained a hardcoded marketing manager summary template paired with completely unrelated current titles. We created a profile consistency validator that compares summary text against the current title. If they mismatch, the candidate is discarded immediately.
