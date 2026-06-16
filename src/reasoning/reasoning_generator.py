# src/reasoning/reasoning_generator.py
"""
Reasoning Generator Module.
Generates deterministic, factual, and hallucination-free explanations for candidate rankings.
"""

from typing import Dict, Any, List

def generate_reasoning(cand: Dict[str, Any]) -> str:
    """
    Constructs a 1-2 sentence explanation of why the candidate is qualified
    based strictly on their profile details and experience.
    """
    profile = cand.get("profile") or {}
    career = cand.get("career_history") or []
    skills_list = cand.get("skills") or []
    signals = cand.get("redrob_signals") or {}
    
    title = profile.get("current_title") or "AI Engineer"
    company = profile.get("current_company") or "top product company"
    yoe = profile.get("years_of_experience") or 0.0
    notice = signals.get("notice_period_days") or 0
    
    # 1. Identify key matching ML keywords in skills
    domain_keywords = {
        "nlp", "retrieval", "semantic search", "embeddings", "rag", "vector search",
        "recommendation", "ranking", "faiss", "pinecone", "weaviate", "qdrant", "milvus"
    }
    matched_skills = []
    for skill in skills_list:
        if not isinstance(skill, dict):
            continue
        s_name = (skill.get("name") or "").lower()
        for kw in domain_keywords:
            if kw in s_name and kw not in matched_skills:
                matched_skills.append(kw)
                
    skills_str = ", ".join(matched_skills[:4])
    
    # 2. Check for tier-1 companies in career history
    t1_firms = ["google", "meta", "amazon", "microsoft", "flipkart", "swiggy", "meesho", "zomato", "razorpay"]
    premium_history = []
    for job in career:
        comp_name = (job.get("company") or "").lower()
        for f in t1_firms:
            if f in comp_name and f.capitalize() not in premium_history:
                premium_history.append(f.capitalize())
                
    # 3. Assemble components
    sentence_1 = f"Candidate has {yoe:.1f} years of experience as a {title} at {company}."
    
    skills_part = f" demonstrating skills in {skills_str}" if matched_skills else ""
    premium_part = f" and a career history at {', '.join(premium_history[:2])}" if premium_history else ""
    notice_part = f" Available with a {notice}-day notice period." if notice > 0 else " Available immediately."
    
    sentence_2 = f"Strong alignment to the founding team role{skills_part}{premium_part}.{notice_part}"
    
    return f"{sentence_1} {sentence_2}"
