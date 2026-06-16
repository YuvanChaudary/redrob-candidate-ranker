# src/jd/location_extractor.py
"""
Location Extractor.
Extracts target location preferences from job description text.
"""

from typing import List, Dict, Any

class LocationExtractor:
    def __init__(self, taxonomy: Dict[str, Any]):
        self.location_list = taxonomy.get("location_preferences") or []

    def extract(self, jd_text: str) -> Dict[str, List[str]]:
        """
        Scan text for location preferences.
        """
        text_lower = jd_text.lower()
        extracted_locations = []
        
        for loc in self.location_list:
            if loc.lower() in text_lower:
                extracted_locations.append(loc)
                
        # Fallback if no locations matched but we have standard target locations in the text
        if not extracted_locations:
            # Check for standard Noida/Pune
            if "pune" in text_lower:
                extracted_locations.append("Pune")
            if "noida" in text_lower:
                extracted_locations.append("Noida")
                
        return {
            "target_locations": extracted_locations
        }
