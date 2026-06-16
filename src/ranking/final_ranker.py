# src/ranking/final_ranker.py
"""
Final Ranker Module.
Computes comprehensive scores for candidates using configured weights, features, and multipliers.
"""

from typing import Dict, Any, List
from datetime import datetime

def compute_final_score(
    cand: Dict[str, Any],
    semantic_score: float,
    scoring_config: Dict[str, Any],
    company_config: Dict[str, Any],
    location_config: Dict[str, Any],
    current_date: datetime
) -> Dict[str, Any]:
    """
    Computes the total score out of 100 and applies multipliers for a single candidate.
    """
    profile = cand.get("profile") or {}
    career = cand.get("career_history") or []
    signals = cand.get("redrob_signals") or {}
    
    weights = scoring_config.get("weights") or {}
    sub_components = scoring_config.get("sub_components") or {}
    
    # 1. Title Alignment Score (0-40)
    current_title = (profile.get("current_title") or "").lower().strip()
    # Starter Title Weights
    title_weights = {
        "senior ai engineer": 40, "lead ai engineer": 40, "nlp engineer": 40, "senior nlp engineer": 40,
        "machine learning engineer": 40, "senior machine learning engineer": 40, "applied ml engineer": 40,
        "ai engineer": 40, "recommendation systems engineer": 40, "search engineer": 40,
        "ml engineer": 30, "ai research engineer": 30, "senior data scientist": 30, "data scientist": 30,
        "data engineer": 20, "analytics engineer": 20, "software engineer (ml)": 20,
        "software engineer": 10, "backend engineer": 10
    }
    title_score = title_weights.get(current_title, 0)
    
    # 2. Semantic Similarity Score (0-30)
    # The raw semantic score is the cosine/dot-product similarity from retrieve_top_k (between 0.0 and 1.0)
    # Scale it to the configured weight (max 30)
    scaled_semantic_score = max(0.0, min(1.0, semantic_score)) * weights.get("semantic_similarity", 30.0)
    
    # 3. Product Company Quality Score (0-15)
    t1_firms = company_config.get("product_tier_1") or []
    t2_firms = company_config.get("product_tier_2") or []
    ai_firms = company_config.get("ai_companies") or []
    
    product_company_score = 0.0
    found_tier1 = False
    found_tier2_or_ai = False
    
    for job in career:
        comp_name = (job.get("company") or "").lower()
        # Check Tier 1
        for f in t1_firms:
            if f in comp_name:
                found_tier1 = True
                break
        # Check Tier 2/AI
        for f in (t2_firms + ai_firms):
            if f in comp_name:
                found_tier2_or_ai = True
                break
                
    if found_tier1:
        product_company_score = weights.get("company_quality", 15.0)  # Max score
    elif found_tier2_or_ai:
        product_company_score = weights.get("company_quality", 15.0) * 0.6  # 60% of max
        
    # 4. Experience Fit Score (0-15)
    experience_score = 0.0
    yoe = profile.get("years_of_experience") or 0.0
    # Target range: 6-8 YoE (15 points), 5-6 or 8-10 YoE (10 points)
    if 6.0 <= yoe <= 8.9:
        experience_score = weights.get("experience_fit", 15.0)
    elif (5.0 <= yoe < 6.0) or (9.0 <= yoe <= 9.9):
        experience_score = weights.get("experience_fit", 15.0) * (10.0 / 15.0)
        
    # Base Score Sum (max 100)
    base_score = title_score + scaled_semantic_score + product_company_score + experience_score
    base_score = min(100.0, base_score)
    
    # --------------------------------------------------------------------------
    # Multipliers
    # --------------------------------------------------------------------------
    mult_cfg = scoring_config.get("multipliers") or {}
    
    # A. Notice Period Multiplier
    notice_days = signals.get("notice_period_days") or 0
    notice_mult = 1.0
    notice_period_cfg = mult_cfg.get("notice_period") or {}
    if notice_days <= 30:
        notice_mult = notice_period_cfg.get("0_to_30_days", 1.0)
    elif 31 <= notice_days <= 60:
        notice_mult = notice_period_cfg.get("31_to_60_days", 0.7)
    elif 61 <= notice_days <= 90:
        notice_mult = notice_period_cfg.get("61_to_90_days", 0.4)
    else:
        notice_mult = notice_period_cfg.get("above_90_days", 0.0)
        
    # B. Availability Decay Multiplier
    last_active = signals.get("last_active_date")
    response_rate = signals.get("recruiter_response_rate") or 1.0
    availability_mult = 1.0
    avail_decay_cfg = mult_cfg.get("availability_decay") or {}
    if last_active:
        try:
            act_dt = datetime.strptime(last_active, "%Y-%m-%d")
            active_days_ago = (current_date - act_dt).days
            if active_days_ago > 180 and response_rate < 0.15:
                availability_mult = avail_decay_cfg.get("inactive_above_180d_poor_response", 0.1)
        except ValueError:
            pass
            
    # C. Open To Work Boost
    otw_mult = 1.0
    if signals.get("open_to_work_flag"):
        otw_mult = mult_cfg.get("open_to_work", 1.05)
        
    # --------------------------------------------------------------------------
    # Final Score Calculation
    # --------------------------------------------------------------------------
    final_score = base_score * notice_mult * availability_mult * otw_mult
    
    return {
        "candidate_id": cand.get("candidate_id"),
        "base_score": base_score,
        "title_score": title_score,
        "semantic_score": scaled_semantic_score,
        "company_score": product_company_score,
        "experience_score": experience_score,
        "notice_multiplier": notice_mult,
        "availability_multiplier": availability_mult,
        "otw_multiplier": otw_mult,
        "final_score": final_score
    }

def rank_candidates(scored_candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Sorts candidate records in descending order of final_score.
    Resolves ties deterministically using candidate_id ascending.
    """
    # Sort key: 1. final_score descending, 2. candidate_id ascending
    return sorted(scored_candidates, key=lambda x: (-x["final_score"], x["candidate_id"]))
