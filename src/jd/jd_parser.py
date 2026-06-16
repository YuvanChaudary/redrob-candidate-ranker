# src/jd/jd_parser.py
"""
JD Parser Module.
Implements negative signal extraction and ranking keyword extraction logic.
"""

from typing import List, Dict, Any

class NegativeSignalExtractor:
    def __init__(self, taxonomy: Dict[str, Any]):
        self.negative_map = taxonomy.get("negative_signals") or {}

    def extract(self, jd_text: str) -> Dict[str, List[str]]:
        """
        Scan text for negative candidate signals to watch out for, returning raw taxonomy keys.
        """
        text_lower = jd_text.lower()
        extracted_negatives = []
        
        for sig_name, keywords in self.negative_map.items():
            if any(kw in text_lower for kw in keywords):
                extracted_negatives.append(sig_name)
                
        return {
            "negative_signals": extracted_negatives
        }

class RankingKeywordExtractor:
    def __init__(self):
        self.tech_keywords = [
            "embeddings", "retrieval", "ranking", "llm", "fine-tuning",
            "vector database", "ndcg", "mrr", "map", "a/b testing",
            "recommender", "search", "indexing", "scoring"
        ]

    def extract(self, jd_text: str) -> Dict[str, List[str]]:
        """
        Extracts high-priority ranking keywords from job description text.
        """
        text_lower = jd_text.lower()
        extracted_keywords = []
        
        for kw in self.tech_keywords:
            if kw in text_lower:
                extracted_keywords.append(kw)
                
        return {
            "ranking_keywords": extracted_keywords
        }
