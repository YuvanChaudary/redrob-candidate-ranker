# src/features/title_classifier.py
"""
Title Classifier Module.
Maps raw candidate job titles to normalized categories and calculates
seniority levels based on semantic keyword rules.
"""

import os
import yaml
from typing import Dict, Any, List, Optional

class TitleClassifier:
    def __init__(self, config_path: Optional[str] = None):
        if config_path is None:
            # Locate relative to project root
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            config_path = os.path.join(base_dir, "configs", "title_taxonomy.yaml")
            
        self.config = {}
        if os.path.exists(config_path):
            with open(config_path, "r", encoding="utf-8") as f:
                self.config = yaml.safe_load(f) or {}
                
        self.categories = self.config.get("categories", [])
        self.category_keywords = self.config.get("keywords", {})
        self.seniority_weights = self.config.get("seniority_weights", {})

    def clean_title(self, title: str) -> str:
        if not title:
            return ""
        return title.lower().strip()

    def classify_title(self, title_str: str) -> Dict[str, Any]:
        """
        Classifies a raw title string into category and computes a seniority score.
        """
        cleaned = self.clean_title(title_str)
        if not cleaned:
            return {
                "title_category": "Other",
                "title_seniority_score": 0
            }

        # 1. Classify Category
        matched_category = "Other"
        for category, kws in self.category_keywords.items():
            for kw in kws:
                if kw in cleaned:
                    matched_category = category
                    break
            if matched_category != "Other":
                break

        # 2. Compute Seniority Score
        # Default seniority is 3 (Engineer level) if any standard keyword is found, else 0
        seniority_score = 0
        
        # Check standard seniority triggers
        matched_seniority = None
        for key, score in self.seniority_weights.items():
            # Match word boundary or token in title
            # Simple check: space before/after key or starts/ends with it
            tokens = cleaned.replace(",", " ").replace(".", " ").split()
            if key in tokens:
                matched_seniority = score
                break
                
        if matched_seniority is not None:
            seniority_score = matched_seniority
        else:
            # If not explicitly matched, check if it contains typical tech words
            tech_words = ["engineer", "developer", "scientist", "analyst", "specialist", "programmer", "architect"]
            if any(tw in cleaned for tw in tech_words):
                seniority_score = 3
            else:
                seniority_score = 2  # default average professional seniority

        return {
            "title_category": matched_category,
            "title_seniority_score": int(seniority_score)
        }
