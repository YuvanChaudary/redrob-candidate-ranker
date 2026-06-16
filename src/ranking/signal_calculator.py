# src/ranking/signal_calculator.py
"""
Signal Calculator Module.
Computes positive alignment signals and negative penalties for candidate ranking.

IMPORTANT: All signals are computed from precomputed feature store columns only.
No raw JSONL re-parsing occurs here.
"""

from typing import Dict, Any


def calculate_candidate_signals(row: Dict[str, Any]) -> Dict[str, float]:
    """
    Calculates positive ranking signals and penalties, each normalized to [0.0, 1.0].
    
    Args:
        row: Feature store row as a dictionary (from candidate_features.parquet).
             All domain flags, career features, and engagement features are precomputed.
    
    Returns:
        Dictionary of signal name -> float value in [0.0, 1.0].
    """
    
    # 1. Retrieval Alignment — uses precomputed domain flags
    retrieval_hits = sum([
        bool(row.get("has_retrieval")),
        bool(row.get("has_ranking")),
        bool(row.get("has_recommendation")),
        bool(row.get("has_search")),
        bool(row.get("has_vector_db")),
        bool(row.get("has_embeddings")),
    ])
    retrieval_alignment = min(1.0, retrieval_hits / 3.0)
    
    # 2. Production ML Signal — uses domain flags + title
    prod_hits = sum([
        bool(row.get("has_ml")),
        bool(row.get("has_ai")),
    ])
    # Boost for senior/staff/lead titles that imply production ownership
    title_cat = str(row.get("title_category", "")).lower()
    if any(t in title_cat for t in ["senior", "staff", "lead", "principal", "head"]):
        prod_hits += 1
    # Product company experience implies production deployments
    if int(row.get("product_company_count", 0)) > 0:
        prod_hits += 1
    production_ml_signal = min(1.0, prod_hits / 3.0)
    
    # 3. Ranking System Signal — uses domain flags for ranking/evaluation metrics
    rank_hits = sum([
        bool(row.get("has_ranking")),
        bool(row.get("has_ndcg")),
        bool(row.get("has_map_metric")),
        bool(row.get("has_mrr")),
        bool(row.get("has_ab_testing")),
    ])
    ranking_system_signal = min(1.0, rank_hits / 2.0)
    
    # 4. Evaluation Framework Signal
    eval_hits = sum([
        bool(row.get("has_ab_testing")),
        bool(row.get("has_ndcg")),
        bool(row.get("has_mrr")),
        bool(row.get("has_map_metric")),
    ])
    evaluation_framework_signal = min(1.0, eval_hits / 1.0)
    
    # 5. Product Company Signal — from precomputed company scores
    product_company_score = float(row.get("product_company_score", 0.0))
    product_company_signal = min(1.0, product_company_score / 15.0)
    if bool(row.get("has_marketplace")) or bool(row.get("has_recruiting_tech")):
        product_company_signal = min(1.0, product_company_signal + 0.2)
    product_company_signal = min(1.0, max(0.0, product_company_signal))
    
    # 6. Startup Mindset Signal — from precomputed career features
    startup_exp = float(row.get("startup_experience_count", 0.0))
    startup_mindset_signal = min(1.0, startup_exp / 2.0)
    
    # 7. Engagement Signal — from precomputed engagement scores
    activity_norm = (float(row.get("activity_score", 1.0)) - 1.0) / 9.0  # activity_score range [1, 10]
    response_norm = float(row.get("response_rate", 1.0))
    job_seeking_norm = min(1.0, float(row.get("job_seeking_score", 0.0)) / 18.0)
    engagement_norm = min(1.0, max(0.0, (float(row.get("engagement_score", 6.3)) - 6.3) / 20.0))
    engagement_signal = 0.3 * activity_norm + 0.3 * response_norm + 0.2 * job_seeking_norm + 0.2 * engagement_norm
    engagement_signal = min(1.0, max(0.0, engagement_signal))
    
    # 8. Notice Period Signal
    notice_days = int(row.get("notice_period_days", 0))
    if notice_days <= 30:
        notice_period_signal = 1.0
    elif notice_days <= 60:
        notice_period_signal = 0.7
    elif notice_days <= 90:
        notice_period_signal = 0.3
    else:
        notice_period_signal = 0.0
        
    # 9. Location Signal — from precomputed location flags
    if any([row.get("is_pune"), row.get("is_noida"), row.get("is_delhi_ncr"),
            row.get("is_mumbai"), row.get("is_hyderabad")]):
        location_signal = 1.0
    elif row.get("is_tier1_city"):
        location_signal = 0.5
    elif row.get("is_india"):
        location_signal = 0.2
    else:
        location_signal = 0.0
        
    # 10. Honeypot Penalty — from precomputed honeypot score
    honeypot_penalty = min(1.0, float(row.get("honeypot_score", 0.0)) / 7.0)
    
    # 11. Research Penalty — from title category
    research_penalty = 0.0
    if row.get("title_category") == "AI Research Engineer":
        research_penalty = 0.5
    # Pure research with no product company experience
    if int(row.get("product_company_count", 0)) == 0 and research_penalty > 0:
        research_penalty = min(1.0, research_penalty + 0.3)
    
    # 12. Consulting Penalty — from precomputed company features
    if row.get("consulting_company_flag"):
        consulting_penalty = 1.0
    elif float(row.get("service_company_count", 0.0)) > 0 and float(row.get("product_company_count", 0.0)) == 0:
        consulting_penalty = 0.8
    else:
        consulting_penalty = 0.0
        
    return {
        "retrieval_alignment": float(retrieval_alignment),
        "production_ml_signal": float(production_ml_signal),
        "ranking_system_signal": float(ranking_system_signal),
        "evaluation_framework_signal": float(evaluation_framework_signal),
        "product_company_signal": float(product_company_signal),
        "startup_mindset_signal": float(startup_mindset_signal),
        "engagement_signal": float(engagement_signal),
        "notice_period_signal": float(notice_period_signal),
        "location_signal": float(location_signal),
        "honeypot_penalty": float(honeypot_penalty),
        "research_penalty": float(research_penalty),
        "consulting_penalty": float(consulting_penalty)
    }
