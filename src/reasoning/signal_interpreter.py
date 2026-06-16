# src/reasoning/signal_interpreter.py
"""
Signal Interpreter Module.
Converts numeric ranking signals and feature store metrics into deterministic,
factual phrases using configuration thresholds.
"""

import os
import yaml
from typing import Dict, Any, List, Optional


class SignalInterpreter:
    def __init__(self, templates_path: Optional[str] = None):
        if templates_path is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            templates_path = os.path.join(base_dir, "configs", "reasoning_templates.yaml")
            
        with open(templates_path, "r", encoding="utf-8") as f:
            self.config = yaml.safe_load(f) or {}
            
        self.thresholds = self.config.get("thresholds", {})
        self.phrases = self.config.get("phrases", {})

    def interpret_candidate(self, row: Dict[str, Any]) -> Dict[str, Any]:
        """
        Interprets a candidate's features and ranking signals.
        
        Args:
            row: Joined row containing features and ranking signals.
            
        Returns:
            Dict containing:
                - primary_match_reasons: List of strong matching phrases
                - positive_signals: List of secondary positive signals
                - negative_signals: List of negative penalty signals
                - shipper_over_researcher: Bool indicating hidden intent match
                - retrieval_alignment_active: Bool indicating retrieval signal active (>= 0.4)
                - production_ml_active: Bool indicating production ml active (>= 0.4)
                - ranking_system_active: Bool indicating ranking system active (>= 0.4)
                - python_backend_ml_active: Bool indicating python/backend ML active (>= 0.5)
                - startup_mindset_active: Bool indicating startup ownership active (>= 0.2)
        """
        primary_match_reasons = []
        positive_signals = []
        negative_signals = []
        
        # 1. Retrieval systems experience
        retrieval_val = float(row.get("retrieval_alignment", 0.0))
        ret_thresh = self.thresholds.get("retrieval_alignment", {})
        ret_phrase = self.phrases.get("retrieval_alignment", {})
        retrieval_alignment_active = retrieval_val >= ret_thresh.get("moderate", 0.4)
        
        if retrieval_val >= ret_thresh.get("strong", 0.7):
            primary_match_reasons.append(ret_phrase.get("strong", "Strong match on retrieval systems experience"))
        elif retrieval_val >= ret_thresh.get("moderate", 0.4):
            primary_match_reasons.append(ret_phrase.get("moderate", "Moderate match on retrieval systems experience"))

        # 2. Production ML deployment
        prod_val = float(row.get("production_ml_signal", 0.0))
        prod_thresh = self.thresholds.get("production_ml_signal", {})
        prod_phrase = self.phrases.get("production_ml_signal", {})
        production_ml_active = prod_val >= prod_thresh.get("moderate", 0.4)
        
        if prod_val >= prod_thresh.get("strong", 0.7):
            primary_match_reasons.append(prod_phrase.get("strong", "Demonstrated production ML deployment"))
        elif prod_val >= prod_thresh.get("moderate", 0.4):
            primary_match_reasons.append(prod_phrase.get("moderate", "Familiarity with production ML deployment"))

        # 3. Ranking/search systems
        rank_val = float(row.get("ranking_system_signal", 0.0))
        rank_thresh = self.thresholds.get("ranking_system_signal", {})
        rank_phrase = self.phrases.get("ranking_system_signal", {})
        ranking_system_active = rank_val >= rank_thresh.get("moderate", 0.4)
        
        if rank_val >= rank_thresh.get("strong", 0.7):
            primary_match_reasons.append(rank_phrase.get("strong", "Strong match on ranking/search systems"))
        elif rank_val >= rank_thresh.get("moderate", 0.4):
            primary_match_reasons.append(rank_phrase.get("moderate", "Experience with ranking/search systems"))

        # 4. Python/backend ML
        # Calculated deterministically from features
        has_ml = bool(row.get("has_ml", False))
        has_ai = bool(row.get("has_ai", False))
        has_python_kw = "python" in str(row.get("current_title", "")).lower() or \
                        "backend" in str(row.get("current_title", "")).lower()
        python_backend_val = 1.0 if (has_ml or has_ai or has_python_kw) else 0.0
        py_thresh = self.thresholds.get("python_backend_ml", {})
        py_phrase = self.phrases.get("python_backend_ml", {})
        python_backend_ml_active = python_backend_val >= py_thresh.get("strong", 0.5)
        
        if python_backend_ml_active:
            primary_match_reasons.append(py_phrase.get("strong", "Demonstrated Python/backend ML skills"))

        # 5. Startup ownership signals
        startup_val = float(row.get("startup_mindset_signal", 0.0))
        startup_thresh = self.thresholds.get("startup_mindset_signal", {})
        startup_phrase = self.phrases.get("startup_mindset_signal", {})
        startup_mindset_active = startup_val >= startup_thresh.get("moderate", 0.2)
        
        if startup_val >= startup_thresh.get("strong", 0.5):
            primary_match_reasons.append(startup_phrase.get("strong", "Strong startup ownership signals"))
            positive_signals.append("Startup mindset detected")
        elif startup_val >= startup_thresh.get("moderate", 0.2):
            primary_match_reasons.append(startup_phrase.get("moderate", "Prior startup experience"))
            positive_signals.append("Startup mindset detected")

        # Notice period and location alignment
        notice_days = int(row.get("notice_period_days", 0))
        if notice_days <= 30:
            positive_signals.append("Short notice period")
            
        location_val = float(row.get("location_signal", 0.0))
        if location_val >= 0.5:
            positive_signals.append("Location alignment with candidate preferences")

        # Negative signals / penalties
        honeypot_val = float(row.get("honeypot_penalty", 0.0))
        hp_thresh = self.thresholds.get("honeypot_penalty", {})
        hp_phrase = self.phrases.get("honeypot_penalty", {})
        if honeypot_val >= hp_thresh.get("detected", 0.1):
            negative_signals.append(hp_phrase.get("detected", "Honeypot/risk signals detected"))

        research_val = float(row.get("research_penalty", 0.0))
        res_thresh = self.thresholds.get("research_penalty", {})
        res_phrase = self.phrases.get("research_penalty", {})
        if research_val >= res_thresh.get("detected", 0.1):
            negative_signals.append(res_phrase.get("detected", "Pure research focus detected"))

        consulting_val = float(row.get("consulting_penalty", 0.0))
        cons_thresh = self.thresholds.get("consulting_penalty", {})
        cons_phrase = self.phrases.get("consulting_penalty", {})
        if consulting_val >= cons_thresh.get("detected", 0.1):
            negative_signals.append(cons_phrase.get("detected", "Minor consulting exposure detected"))

        # Hidden intent: shipper_over_researcher
        # Matches if candidate has product or startup company experience and has no significant research penalty
        product_company_count = int(row.get("product_company_count", 0))
        startup_company_count = int(row.get("startup_experience_count", 0))
        has_shipped = product_company_count > 0 or startup_company_count > 0
        not_pure_researcher = research_val < 0.1
        shipper_over_researcher = bool(has_shipped and not_pure_researcher)

        return {
            "primary_match_reasons": primary_match_reasons,
            "positive_signals": list(set(positive_signals)),  # Deduplicate just in case
            "negative_signals": list(set(negative_signals)),
            "shipper_over_researcher": shipper_over_researcher,
            "retrieval_alignment_active": retrieval_alignment_active,
            "production_ml_active": production_ml_active,
            "ranking_system_active": ranking_system_active,
            "python_backend_ml_active": python_backend_ml_active,
            "startup_mindset_active": startup_mindset_active
        }
