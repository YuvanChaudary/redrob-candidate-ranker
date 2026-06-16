# src/jd/behavioral_signal_extractor.py
"""
Behavioral Signal Extractor.
Extracts qualitative behavioral preferences and hidden intent signals from job description text.
"""

from typing import List, Dict, Any

class BehavioralSignalExtractor:
    def __init__(self, taxonomy: Dict[str, Any]):
        self.behavior_map = taxonomy.get("behavioral_signals") or {}
        self.hidden_intent_map = taxonomy.get("hidden_intent_signals") or {}

    def extract(self, jd_text: str) -> Dict[str, List[str]]:
        """
        Scan text for behavioral preferences and implicit intent signals.
        """
        text_lower = jd_text.lower()
        extracted_behaviors = []
        extracted_intents = []
        
        # Scan standard behaviors
        for behavior_name, keywords in self.behavior_map.items():
            if any(kw in text_lower for kw in keywords):
                extracted_behaviors.append(behavior_name.replace("_", " ").title())
                
        # Scan hidden intent signals
        for intent_name, keywords in self.hidden_intent_map.items():
            if any(kw in text_lower for kw in keywords):
                extracted_intents.append(intent_name)
                
        return {
            "behavioral_signals": extracted_behaviors,
            "hidden_intent_signals": extracted_intents
        }
