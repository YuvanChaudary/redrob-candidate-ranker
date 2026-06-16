# src/retrieval/semantic_retriever.py
"""
Semantic Retriever module.
Performs vector dot product search over precomputed candidate embeddings.
"""

import json
import os
import numpy as np
from typing import List, Dict, Any, Tuple

def load_embeddings(file_path: str) -> np.ndarray:
    """
    Load the precomputed candidate embedding matrix (.npy).
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Embeddings matrix file not found: {file_path}")
    return np.load(file_path, mmap_mode="r")

def load_candidate_mapping(file_path: str) -> List[str]:
    """
    Load the candidate ID to row index mapping list (.json).
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Candidate mapping file not found: {file_path}")
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)

def retrieve_top_k(
    jd_embedding: np.ndarray,
    embeddings_matrix: np.ndarray,
    candidate_ids: List[str],
    top_k: int = 1000
) -> List[Tuple[str, float]]:
    """
    Retrieve top K candidate IDs sorted by dot product similarity.
    Assumes both the query embedding and precomputed matrix are normalized.
    """
    if len(jd_embedding.shape) == 1:
        jd_embedding = jd_embedding.reshape(1, -1)
        
    # Dot product computes cosine similarity for L2 normalized vectors
    similarities = np.dot(embeddings_matrix, jd_embedding.T).flatten()
    
    # Get top K indices in descending order
    top_indices = np.argsort(similarities)[::-1][:top_k]
    
    results = []
    for idx in top_indices:
        results.append((candidate_ids[idx], float(similarities[idx])))
        
    return results
