# src/features/company_mapper.py
"""
Company Mapper Module.
Classifies company name into types (Product, Service, Startup, Other)
and assigns corresponding intelligence scores and flags.
"""

import os
import yaml
from typing import Dict, Any, List, Optional

class CompanyMapper:
    def __init__(self, config_path: Optional[str] = None):
        if config_path is None:
            # Locate relative to project root
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            config_path = os.path.join(base_dir, "configs", "company_weights.yaml")
            
        self.config = {}
        if os.path.exists(config_path):
            with open(config_path, "r", encoding="utf-8") as f:
                self.config = yaml.safe_load(f) or {}
                
        self.tier1_companies = [c.lower() for c in self.config.get("tier1_companies", [])]
        self.consulting_companies = [c.lower() for c in self.config.get("consulting_companies", [])]
        self.startups = [c.lower() for c in self.config.get("startups", [])]
        
        scores_cfg = self.config.get("scores", {})
        self.product_default = float(scores_cfg.get("product_default_score", 8.0))
        self.service_default = float(scores_cfg.get("service_default_score", 2.0))
        self.startup_default = float(scores_cfg.get("startup_default_score", 6.0))
        self.tier1_boost = float(scores_cfg.get("tier1_company_boost", 5.0))
        self.tier1_product_boost = float(scores_cfg.get("tier1_product_boost", 7.0))

    def clean_name(self, company_name: str) -> str:
        if not company_name:
            return ""
        return company_name.lower().strip()

    def classify_company(self, company_name: str) -> Dict[str, Any]:
        """
        Classifies a company name and computes intelligence scores.
        """
        name = self.clean_name(company_name)
        if not name:
            return {
                "company_type": "Other",
                "product_company_score": 0.0,
                "service_company_score": 0.0,
                "startup_score": 0.0,
                "tier1_company_flag": False,
                "tier1_product_flag": False,
                "consulting_company_flag": False
            }

        is_tier1 = any(t in name for t in self.tier1_companies)
        is_consulting = any(c in name for c in self.consulting_companies)
        is_startup = any(s in name for s in self.startups)
        
        # Classification rules
        if is_tier1:
            company_type = "Product"
            tier1_company_flag = True
            tier1_product_flag = True
            consulting_company_flag = False
            product_score = self.product_default + self.tier1_product_boost
            service_score = 0.0
            startup_score = 0.0
        elif is_consulting:
            company_type = "Service"
            tier1_company_flag = False
            tier1_product_flag = False
            consulting_company_flag = True
            product_score = 0.0
            service_score = self.service_default
            startup_score = 0.0
        elif is_startup:
            company_type = "Startup"
            tier1_company_flag = False
            tier1_product_flag = False
            consulting_company_flag = False
            product_score = self.product_default * 0.8  # Slight reduction for startups
            service_score = 0.0
            startup_score = self.startup_default
        else:
            # Check simple heuristics for service names
            service_keywords = ["technologies", "solutions", "consulting", "services", "systems", "global", "infotech", "software solutions"]
            is_heuristic_service = any(kw in name for kw in service_keywords)
            
            if is_heuristic_service:
                company_type = "Service"
                product_score = 0.0
                service_score = self.service_default * 0.5
                startup_score = 0.0
                consulting_company_flag = True
            else:
                company_type = "Product"
                product_score = self.product_default
                service_score = 0.0
                startup_score = 0.0
                consulting_company_flag = False
                
            tier1_company_flag = False
            tier1_product_flag = False

        return {
            "company_type": company_type,
            "product_company_score": float(product_score),
            "service_company_score": float(service_score),
            "startup_score": float(startup_score),
            "tier1_company_flag": bool(tier1_company_flag),
            "tier1_product_flag": bool(tier1_product_flag),
            "consulting_company_flag": bool(consulting_company_flag)
        }
