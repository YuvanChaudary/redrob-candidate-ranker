# src/features/honeypot_features.py
"""
Honeypot Features Module.
Engineers risk indicators and anomaly scores to identify potential synthetic profiles.
"""

import os
import yaml
from datetime import datetime
from typing import Dict, Any, List, Optional

class HoneypotDetector:
    def __init__(self, config_path: Optional[str] = None):
        if config_path is None:
            # Locate relative to project root
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            config_path = os.path.join(base_dir, "configs", "honeypot_rules.yaml")
            
        self.config = {}
        if os.path.exists(config_path):
            with open(config_path, "r", encoding="utf-8") as f:
                self.config = yaml.safe_load(f) or {}
                
        self.rules = self.config.get("rules", {})
        self.weights = self.config.get("weights", {})
        
        self.max_allowed_expert_skills = self.rules.get("max_allowed_expert_skills", 8)
        self.expert_zero_months_limit = self.rules.get("expert_zero_months_limit", 0)
        self.overlapping_months_limit = self.rules.get("overlapping_months_limit", 3)
        self.max_logical_experience_years = self.rules.get("max_logical_experience_years", 40)
        self.experience_ratio_threshold = self.rules.get("experience_ratio_threshold", 0.5)

    def parse_date(self, date_str: Optional[str], default_date: datetime) -> datetime:
        if not date_str:
            return default_date
        try:
            return datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            return default_date

    def analyze_honeypots(self, cand: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extracts risk flags and computes an aggregated honeypot risk score.
        """
        profile = cand.get("profile") or {}
        career = cand.get("career_history") or []
        skills = cand.get("skills") or []
        
        ref_current_date = datetime(2026, 6, 15)
        
        # 1. Chronology violation (start_date > end_date)
        chronology_violation = False
        current_jobs_count = 0
        summed_duration_months = 0
        
        parsed_jobs = []
        
        for job in career:
            if not isinstance(job, dict):
                continue
                
            start_s = job.get("start_date")
            end_s = job.get("end_date")
            is_curr = bool(job.get("is_current"))
            
            if is_curr:
                current_jobs_count += 1
                
            start_dt = self.parse_date(start_s, ref_current_date)
            end_dt = self.parse_date(end_s, ref_current_date) if not is_curr else ref_current_date
            
            # Duration count
            dur = job.get("duration_months") or 0
            summed_duration_months += dur
            
            if start_dt > end_dt:
                chronology_violation = True
                
            parsed_jobs.append({
                "start": start_dt,
                "end": end_dt,
                "is_current": is_curr
            })
            
        possible_date_inconsistency = chronology_violation
        
        # 2. Multiple current jobs flag
        multiple_current_jobs = current_jobs_count > 1
        
        # 3. Overlapping roles flag (overlapping dates for non-current roles)
        overlapping_roles = False
        non_current_jobs = [j for j in parsed_jobs if not j["is_current"]]
        
        for i in range(len(non_current_jobs)):
            for j in range(i + 1, len(non_current_jobs)):
                j1 = non_current_jobs[i]
                j2 = non_current_jobs[j]
                
                # Check overlap: start1 < end2 and start2 < end1
                if j1["start"] < j2["end"] and j2["start"] < j1["end"]:
                    # Overlap interval
                    overlap_start = max(j1["start"], j2["start"])
                    overlap_end = min(j1["end"], j2["end"])
                    overlap_days = (overlap_end - overlap_start).days
                    overlap_months = overlap_days / 30.4
                    if overlap_months > self.overlapping_months_limit:
                        overlapping_roles = True
                        break
            if overlapping_roles:
                break
                
        # 4. Expert zero months & excessive expert skills
        expert_skills_count = 0
        expert_zero_months_count = 0
        
        for s in skills:
            if not isinstance(s, dict):
                continue
            name = s.get("name") or ""
            proficiency = (s.get("proficiency") or "").lower()
            duration = s.get("duration_months") or 0
            
            if proficiency == "expert":
                expert_skills_count += 1
                if duration <= self.expert_zero_months_limit:
                    expert_zero_months_count += 1
                    
        excessive_expert_skills = expert_skills_count > self.max_allowed_expert_skills
        expert_zero_months_flag = expert_zero_months_count > 0
        
        # Skill inflation score calculation
        skill_inflation_score = float(expert_zero_months_count * 3.0)
        if excessive_expert_skills:
            skill_inflation_score += 5.0
            
        # 5. Impossible experience claim
        profile_yoe = float(profile.get("years_of_experience") or 0.0)
        summed_yoe = summed_duration_months / 12.0
        
        yoe_inconsistency = False
        impossible_experience_claim = False
        
        # Check if profile YoE is logically impossible (> 40 years)
        if profile_yoe > self.max_logical_experience_years:
            impossible_experience_claim = True
            
        # Check mismatch
        if profile_yoe > 0:
            deviation = abs(summed_yoe - profile_yoe)
            # Flag if the difference is more than 50% of the profile YoE and greater than 1.5 years
            if deviation > (self.experience_ratio_threshold * profile_yoe) and deviation > 1.5:
                yoe_inconsistency = True
        elif summed_yoe > 1.0:
            yoe_inconsistency = True
            
        # 6. Aggregate risk count and score
        anomaly_count = 0
        honeypot_score = 0.0
        
        if possible_date_inconsistency:
            anomaly_count += 1
            honeypot_score += self.weights.get("chronology_violation", 5.0)
            
        if multiple_current_jobs:
            anomaly_count += 1
            honeypot_score += self.weights.get("multiple_current_jobs", 3.0)
            
        if expert_zero_months_flag:
            anomaly_count += 1
            honeypot_score += self.weights.get("expert_zero_months", 4.0)
            
        if excessive_expert_skills:
            anomaly_count += 1
            honeypot_score += self.weights.get("excessive_expert_skills", 3.0)
            
        if yoe_inconsistency:
            anomaly_count += 1
            honeypot_score += self.weights.get("yoe_inconsistency", 4.0)
            
        if overlapping_roles:
            anomaly_count += 1
            honeypot_score += self.weights.get("overlapping_roles", 2.0)
            
        if impossible_experience_claim:
            anomaly_count += 1
            honeypot_score += self.weights.get("impossible_experience_claim", 5.0)

        return {
            "honeypot_score": float(honeypot_score),
            "possible_date_inconsistency": bool(possible_date_inconsistency),
            "impossible_experience_claim": bool(impossible_experience_claim),
            "skill_inflation_score": float(skill_inflation_score),
            "excessive_expert_skills": bool(excessive_expert_skills),
            "overlapping_roles_flag": bool(overlapping_roles),
            "career_anomaly_count": int(anomaly_count)
        }
