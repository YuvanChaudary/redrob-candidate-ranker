# Retrieval Strategy Documentation

This document describes the retrieval phase, explainability calculations, and indexing strategy.

## Vector Search & Embeddings

*   **Embedding Model:** `BAAI/bge-large-en-v1.5`
*   **Vector Dimensions:** 1,024
*   **Metric:** Cosine Similarity / Dot Product (since vectors are L2-normalized).

### Document Composition
To ensure semantic matching captures both current title alignment and historical experience, the document block representing each candidate is concatenated as follows:

```text
Current Title: <current_title>
Headline: <headline>
Summary: <summary>
Career History: Role 1: <job_title>. Description: <job_description> Role 2: ...
```

If a candidate has no career history, the block falls back strictly to the `profile.summary`.

## Hybrid Retrieval Strategy

Rather than scanning the raw 100k JSONL records on-the-fly (which takes several minutes), the pipeline utilizes a two-stage hybrid approach:

1.  **Stage 1: Semantic Retrieval (First Stage Filter):** A fast matrix multiplication is performed on the normalized precomputed candidate embeddings (`precomputed_embeddings.npy`) against the job description query embedding. The top 1,000 candidate IDs are selected. This step acts as a recall-focused search.
2.  **Stage 2: Heuristic Scoring & Hard Filtering (Second Stage Ranker):** Only the 1,000 retrieved candidate profiles are loaded from `candidates.jsonl`. We apply the Stage 1 hard filters (marketing manager traps, consulting exclusions, date mismatches) and compute the Stage 2 scores. 

This hybrid approach ensures high precision ranking, respects all rules, and executes in **under 2 seconds**.
