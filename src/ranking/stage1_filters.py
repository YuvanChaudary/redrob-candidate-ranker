# src/ranking/stage1_filters.py
"""
Stage 1 Filtering Module.
Applies hard rules to filter out candidate records before detailed feature scoring.
"""

from typing import Dict, Any, List
from datetime import datetime

def filter_marketing_candidates(cand: Dict[str, Any]) -> bool:
    """
    Identify and filter out candidates with the synthetic mismatch trap:
    marketing manager text in summary/headline but holding a non-marketing current title.
    Returns True if the candidate should be DISCARDED, False otherwise.
    """
    profile = cand.get("profile") or {}
    summary = (profile.get("summary") or "").lower()
    headline = (profile.get("headline") or "").lower()
    current_title = (profile.get("current_title") or "").lower()
    
    has_marketing_boilerplate = ("marketing manager" in summary or "marketing manager" in headline)
    is_marketing_title = ("marketing" in current_title)
    
    # Mismatch trap: claims to be marketing manager in summary, but title has no marketing
    if has_marketing_boilerplate and not is_marketing_title:
        return True
        
    return False

def filter_consulting_only_profiles(cand: Dict[str, Any], consulting_firms: List[str]) -> bool:
    """
    Filter out candidates who have worked ONLY at consulting/IT services firms.
    Returns True if the candidate should be DISCARDED, False otherwise.
    """
    career = cand.get("career_history") or []
    if not career:
        return False  # No career history to filter (might be flagged elsewhere)
        
    for job in career:
        comp_name = (job.get("company") or "").lower()
        # Check if the company is in our consulting services list
        is_consulting = False
        for cf in consulting_firms:
            if cf in comp_name:
                is_consulting = True
                break
        # If even one company is not a consulting firm, they are not consulting-only
        if not is_consulting:
            return False
            
    return True

def filter_experience_outliers(cand: Dict[str, Any]) -> bool:
    """
    Filters candidates based on timeline anomalies and experience mismatches.
    Traps checked:
      - End date before start date in any role.
      - Multiple concurrent jobs marked as is_current.
      - Summed role durations differ from profile.years_of_experience by >50%.
    Returns True if the candidate should be DISCARDED, False otherwise.
    """
    profile = cand.get("profile") or {}
    career = cand.get("career_history") or []
    
    current_jobs_count = 0
    summed_duration_months = 0
    has_date_mismatch = False
    
    for job in career:
        if not isinstance(job, dict):
            continue
            
        dur = job.get("duration_months") or 0
        summed_duration_months += dur
        
        if job.get("is_current"):
            current_jobs_count += 1
            
        start = job.get("start_date")
        end = job.get("end_date")
        if start and end:
            try:
                s_dt = datetime.strptime(start, "%Y-%m-%d")
                e_dt = datetime.strptime(end, "%Y-%m-%d")
                if e_dt < s_dt:
                    has_date_mismatch = True
            except ValueError:
                pass
                
    # Discard if end_date < start_date
    if has_date_mismatch:
        return True
        
    # Discard if more than 1 current job
    if current_jobs_count > 1:
        return True
        
    profile_yoe = profile.get("years_of_experience") or 0.0
    summed_yoe = summed_duration_months / 12.0
    
    # Discard if experience is zero but history has jobs, or vice versa, or deviation > 50%
    if profile_yoe > 0:
        deviation = abs(summed_yoe - profile_yoe)
        if deviation > (0.50 * profile_yoe):
            return True
    elif summed_yoe > 0.5:
        # Profile claims 0 years of experience, but has >6 months of job history
        return True
        
    return False

def filter_cv_only_profiles(cand: Dict[str, Any]) -> bool:
    """
    Filters candidates who have no meaningful profile text content.
    Returns True if the candidate should be DISCARDED, False otherwise.
    """
    profile = cand.get("profile") or {}
    summary = (profile.get("summary") or "").strip()
    headline = (profile.get("headline") or "").strip()
    current_title = (profile.get("current_title") or "").strip()
    
    if not summary and not headline and not current_title:
        return True
        
    return False
