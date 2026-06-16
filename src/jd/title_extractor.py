# src/jd/title_extractor.py
"""
Title Extractor.
Extracts target titles and experience range bounds from job description text.
"""

import re
from typing import List, Dict, Any

class TitleExtractor:
    def __init__(self, taxonomy: Dict[str, Any]):
        self.target_titles_list = taxonomy.get("target_titles") or []
        self.exp_profile = taxonomy.get("experience_profile") or {"minimum": 5, "preferred": 6, "maximum": 9}

    def extract(self, jd_text: str) -> Dict[str, Any]:
        """
        Scan text for target titles and experience ranges.
        """
        text_lower = jd_text.lower()
        extracted_titles = []
        
        # Scan target titles (e.g. ai engineer, ml engineer)
        for title in self.target_titles_list:
            if title in text_lower:
                extracted_titles.append(title)
                
        # Parse experience bounds
        exp_min = self.exp_profile.get("minimum", 5)
        exp_pref = self.exp_profile.get("preferred", 6)
        exp_max = self.exp_profile.get("maximum", 9)
        
        # Regex check for experience range override
        match = re.search(r"(\d+)\s*[-–]\s*(\d+)\s*years", text_lower)
        if match:
            try:
                exp_min = int(match.group(1))
                exp_max = int(match.group(2))
                # Adjust preferred if needed
                exp_pref = exp_min + 1
            except ValueError:
                pass
                
        return {
            "target_titles": extracted_titles,
            "experience_range": {
                "minimum": int(exp_min),
                "preferred": int(exp_pref),
                "maximum": int(exp_max)
            }
        }
