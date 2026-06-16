# src/retrieval/schemas.py
"""
Retrieval Schemas.
Defines typing specifications for structured candidate retrieval records.
"""

from typing import TypedDict

class RetrievalRecord(TypedDict):
    candidate_id: str
    semantic_similarity: float
    must_have_match: float
    title_alignment: float
    experience_alignment: float
    company_signal: float
    location_alignment: float
    honeypot_risk: float
    retrieval_score: float
