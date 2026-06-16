# src/jd/company_signal_extractor.py
"""
Company Signal Extractor.
Extracts positive target companies and negative company exclusions.
"""

from typing import List, Dict, Any

class CompanySignalExtractor:
    def __init__(self, taxonomy: Dict[str, Any]):
        comp_tax = taxonomy.get("target_companies") or {}
        self.positive_keywords = comp_tax.get("positive") or []
        self.negative_keywords = comp_tax.get("negative") or []

    def extract(self, jd_text: str) -> Dict[str, List[str]]:
        """
        Scan text for positive and negative company signals.
        """
        text_lower = jd_text.lower()
        pos_companies = []
        neg_companies = []
        
        # Check target companies
        for c in self.positive_keywords:
            if c in text_lower:
                pos_companies.append(c)
                
        # Check excluded/service companies
        for c in self.negative_keywords:
            if c in text_lower:
                neg_companies.append(c)
                
        # Ensure default product and startup preferences are captured if present in text
        if "product" in text_lower and "product companies" not in pos_companies:
            pos_companies.append("product companies")
        if "startup" in text_lower and "startups" not in pos_companies:
            pos_companies.append("startups")
            
        return {
            "target_companies": pos_companies,
            "negative_companies": neg_companies
        }
