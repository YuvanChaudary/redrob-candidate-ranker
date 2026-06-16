# src/jd/evaluation_signal_extractor.py
"""
Evaluation Signal Extractor.
Extracts ranking metrics and offline/online validation signals from job description text.
"""

from typing import List, Dict, Any

class EvaluationSignalExtractor:
    def __init__(self, taxonomy: Dict[str, Any]):
        self.eval_map = taxonomy.get("evaluation_signals") or {}

    def extract(self, jd_text: str) -> Dict[str, List[str]]:
        """
        Scan text for evaluation preferences.
        """
        text_lower = jd_text.lower()
        extracted_evals = []
        
        for eval_name, keywords in self.eval_map.items():
            if any(kw in text_lower for kw in keywords):
                extracted_evals.append(eval_name.replace("_", " ").title())
                
        # Handle custom metrics casing like NDCG, MRR, MAP
        formatted_evals = []
        for val in extracted_evals:
            if val.lower() in ["ndcg", "mrr", "map"]:
                formatted_evals.append(val.upper())
            else:
                formatted_evals.append(val)
                
        return {
            "evaluation_signals": formatted_evals
        }
