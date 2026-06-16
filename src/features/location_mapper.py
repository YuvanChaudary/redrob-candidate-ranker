# src/features/location_mapper.py
"""
Location Mapper Module.
Processes candidate locations and generates geographic classifications and relocation indicators.
"""

import os
import yaml
from typing import Dict, Any, List, Optional

class LocationMapper:
    def __init__(self, config_path: Optional[str] = None):
        if config_path is None:
            # Locate relative to project root
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            config_path = os.path.join(base_dir, "configs", "location_weights.yaml")
            
        self.config = {}
        if os.path.exists(config_path):
            with open(config_path, "r", encoding="utf-8") as f:
                self.config = yaml.safe_load(f) or {}
                
        self.target_city = self.config.get("target_city", "bangalore")
        self.tier1_cities = [c.lower() for c in self.config.get("tier1_cities", [])]
        self.city_mappings = self.config.get("city_mappings", {})

    def parse_location(self, loc_str: Optional[str], country_str: Optional[str], signals: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parses location text and determines flags.
        """
        if not loc_str:
            loc_str = ""
        cleaned_loc = loc_str.lower().strip()
        cleaned_country = (country_str or "").lower().strip()

        # Check country
        is_india = (cleaned_country == "india" or "india" in cleaned_loc)

        # Detect specific cities
        is_bangalore = "bangalore" in cleaned_loc or "bengaluru" in cleaned_loc
        is_pune = "pune" in cleaned_loc
        is_noida = "noida" in cleaned_loc
        is_hyderabad = "hyderabad" in cleaned_loc
        is_mumbai = "mumbai" in cleaned_loc
        is_delhi_ncr = "delhi" in cleaned_loc or "ncr" in cleaned_loc or "gurgaon" in cleaned_loc or "gurugram" in cleaned_loc or "noida" in cleaned_loc

        # Check Tier-1 city status
        is_tier1_city = any(tc in cleaned_loc for tc in self.tier1_cities)
        
        # Needs Relocation rule
        # Candidate needs relocation if they are not in Bangalore, and they are working onsite/hybrid
        preferred_mode = (signals.get("preferred_work_mode") or "").lower()
        
        # If candidate is already in Bangalore, they do not need relocation
        if is_bangalore:
            needs_relocation = False
        else:
            # If not in Bangalore, check if work mode is remote.
            if preferred_mode == "remote":
                needs_relocation = False
            else:
                needs_relocation = True

        return {
            "is_pune": bool(is_pune),
            "is_noida": bool(is_noida),
            "is_delhi_ncr": bool(is_delhi_ncr),
            "is_bangalore": bool(is_bangalore),
            "is_hyderabad": bool(is_hyderabad),
            "is_mumbai": bool(is_mumbai),
            "is_tier1_city": bool(is_tier1_city),
            "is_india": bool(is_india),
            "needs_relocation": bool(needs_relocation)
        }
