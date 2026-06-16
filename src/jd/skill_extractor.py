# src/jd/skill_extractor.py
"""
Skill Extractor.
Extracts required and preferred skills from job description text in standardized casing.
"""

from typing import List, Dict, Any

class SkillExtractor:
    def __init__(self, taxonomy: Dict[str, Any]):
        self.required_map = taxonomy.get("required_skills") or {}
        self.preferred_map = taxonomy.get("preferred_skills") or {}

    def extract(self, jd_text: str) -> Dict[str, List[str]]:
        """
        Scan text for required and preferred skills, returning standardized lowercased keys.
        """
        text_lower = jd_text.lower()
        req_extracted = []
        pref_extracted = []
        
        # Scan required skills
        for skill_name, keywords in self.required_map.items():
            if any(kw in text_lower for kw in keywords):
                req_extracted.append(skill_name)
                
        # Scan preferred skills
        for skill_name, keywords in self.preferred_map.items():
            if any(kw in text_lower for kw in keywords):
                pref_extracted.append(skill_name)
                
        return {
            "required_skills": req_extracted,
            "preferred_skills": pref_extracted
        }
