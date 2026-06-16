# src/jd/jd_profile_builder.py
"""
JD Profile Builder.
Loads the taxonomy config and coordinates all extractors to build the final JDProfile.
"""

import os
import yaml
from typing import Dict, Any, List, Optional

from src.jd.schemas import JDProfile
from src.jd.skill_extractor import SkillExtractor
from src.jd.title_extractor import TitleExtractor
from src.jd.company_signal_extractor import CompanySignalExtractor
from src.jd.location_extractor import LocationExtractor
from src.jd.behavioral_signal_extractor import BehavioralSignalExtractor
from src.jd.evaluation_signal_extractor import EvaluationSignalExtractor
from src.jd.jd_parser import NegativeSignalExtractor, RankingKeywordExtractor

class JDProfileBuilder:
    def __init__(self, config_path: Optional[str] = None):
        if config_path is None:
            # Locate relative to project root
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            config_path = os.path.join(base_dir, "configs", "jd_taxonomy.yaml")
            
        self.taxonomy = {}
        if os.path.exists(config_path):
            with open(config_path, "r", encoding="utf-8") as f:
                self.taxonomy = yaml.safe_load(f) or {}
                
        self.skill_extractor = SkillExtractor(self.taxonomy)
        self.title_extractor = TitleExtractor(self.taxonomy)
        self.company_extractor = CompanySignalExtractor(self.taxonomy)
        self.location_extractor = LocationExtractor(self.taxonomy)
        self.behavioral_extractor = BehavioralSignalExtractor(self.taxonomy)
        self.evaluation_extractor = EvaluationSignalExtractor(self.taxonomy)
        self.negative_extractor = NegativeSignalExtractor(self.taxonomy)
        self.keyword_extractor = RankingKeywordExtractor()
        
        self.weights = self.taxonomy.get("signal_weights") or {}
        self.must_haves = self.taxonomy.get("must_have_signals") or []
        self.nice_to_haves = self.taxonomy.get("nice_to_have_signals") or []

    def build_profile(self, jd_text: str) -> JDProfile:
        """
        Coordinates all modular extractors to produce the final enhanced structured JDProfile.
        """
        skills = self.skill_extractor.extract(jd_text)
        title_info = self.title_extractor.extract(jd_text)
        companies = self.company_extractor.extract(jd_text)
        locations = self.location_extractor.extract(jd_text)
        behaviors_info = self.behavioral_extractor.extract(jd_text)
        evals = self.evaluation_extractor.extract(jd_text)
        negatives = self.negative_extractor.extract(jd_text)
        
        profile: JDProfile = {
            "required_skills": skills["required_skills"],
            "preferred_skills": skills["preferred_skills"],
            "negative_signals": negatives["negative_signals"],
            "target_titles": title_info["target_titles"],
            "target_companies": companies["target_companies"],
            "target_locations": locations["target_locations"],
            "behavioral_signals": behaviors_info["behavioral_signals"],
            "evaluation_signals": evals["evaluation_signals"],
            "experience_range": title_info["experience_range"],
            "signal_weights": self.weights,
            "hidden_intent_signals": behaviors_info["hidden_intent_signals"],
            "must_have_signals": self.must_haves,
            "nice_to_have_signals": self.nice_to_haves
        }
        
        return profile
