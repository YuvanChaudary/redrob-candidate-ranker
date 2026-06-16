# src/ranking/ranking_schemas.py
"""
Ranking Schemas.
Defines typing specifications for structured ranking records, diagnostics, and reports.
"""

from typing import TypedDict, List, Dict, Any

class RankingRecord(TypedDict):
    candidate_id: str
    semantic_similarity: float
    retrieval_alignment: float
    production_ml_signal: float
    ranking_system_signal: float
    product_company_signal: float
    evaluation_framework_signal: float
    startup_mindset_signal: float
    engagement_signal: float
    notice_period_signal: float
    location_signal: float
    honeypot_penalty: float
    research_penalty: float
    consulting_penalty: float
    final_rank_score: float
    rank: int

class RankingDiagnostics(TypedDict):
    candidate_count: int
    top_score: float
    median_score: float
    bottom_score: float
    mean_score: float
    score_std: float
    runtime_seconds: float
    top_signals_distribution: Dict[str, float]
    penalty_distribution: Dict[str, float]

class RankingReport(TypedDict):
    candidate_count: int
    top_score: float
    median_score: float
    bottom_score: float
    mean_score: float
    score_std: float
    runtime_seconds: float
    top_signals_distribution: Dict[str, float]
    penalty_distribution: Dict[str, float]
    top_50_candidate_preview: List[Dict[str, Any]]
