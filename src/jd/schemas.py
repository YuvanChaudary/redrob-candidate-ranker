# src/jd/schemas.py
"""
JD Schemas.
Defines typing specifications for the structured Job Description Profile.
"""

from typing import TypedDict, List, Dict, Any

class JDProfile(TypedDict):
    required_skills: List[str]
    preferred_skills: List[str]
    negative_signals: List[str]
    target_titles: List[str]
    target_companies: List[str]
    target_locations: List[str]
    behavioral_signals: List[str]
    evaluation_signals: List[str]
    experience_range: Dict[str, int]
    signal_weights: Dict[str, int]
    hidden_intent_signals: List[str]
    must_have_signals: List[str]
    nice_to_have_signals: List[str]
