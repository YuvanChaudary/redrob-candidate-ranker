# src/features/feature_builder.py
"""
Feature Builder Module.
Coordinates the extraction and mapping of candidate profile data into
structured features for downstream applications.
"""

import os
from datetime import datetime
import numpy as np
from typing import Dict, Any, List, Optional

from src.features.company_mapper import CompanyMapper
from src.features.title_classifier import TitleClassifier
from src.features.location_mapper import LocationMapper
from src.features.honeypot_features import HoneypotDetector

class FeatureBuilder:
    def __init__(self, config_dir: Optional[str] = None):
        if config_dir is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            config_dir = os.path.join(base_dir, "configs")
            
        self.company_mapper = CompanyMapper(os.path.join(config_dir, "company_weights.yaml"))
        self.title_classifier = TitleClassifier(os.path.join(config_dir, "title_taxonomy.yaml"))
        self.location_mapper = LocationMapper(os.path.join(config_dir, "location_weights.yaml"))
        self.honeypot_detector = HoneypotDetector(os.path.join(config_dir, "honeypot_rules.yaml"))
        
        self.ref_date = datetime(2026, 6, 15)

    def extract_domain_features(self, text_blob: str) -> Dict[str, bool]:
        """
        Extracts binary domain features from the candidate profile text representation.
        """
        cleaned = text_blob.lower()
        
        keywords = {
            "has_ai": ["ai ", " ai", "artificial intelligence", "deep learning", "neural network", "transformer", "generative ai"],
            "has_ml": ["machine learning", " ml ", " ml"],
            "has_nlp": ["nlp", "natural language processing", "bert", "gpt", "text processing", "ner"],
            "has_search": ["search", "information retrieval", "solr", "lucene", "elastic search", "opensearch", "bm25"],
            "has_recommendation": ["recommendation", "recommender", "collaborative filtering", "personalization"],
            "has_ranking": ["ranking", "learning to rank", "ltr", "ranker"],
            "has_retrieval": ["retrieval", "semantic search", "dense search"],
            "has_vector_db": ["vector database", "vector search", "faiss", "pinecone", "weaviate", "qdrant", "milvus", "chroma"],
            "has_embeddings": ["embeddings", "vector representation", "word2vec", "sentence-transformers"],
            "has_llm": ["llm", "large language model", "langchain", "llama", "claude", "rag "],
            "has_finetuning": ["fine-tuning", "finetuning", "lora", "qlora", "parameter-efficient"],
            "has_faiss": ["faiss"],
            "has_elasticsearch": ["elasticsearch", "elastic search"],
            "has_opensearch": ["opensearch", "open search"],
            "has_qdrant": ["qdrant"],
            "has_pinecone": ["pinecone"],
            "has_weaviate": ["weaviate"],
            "has_milvus": ["milvus"],
            "has_ab_testing": ["a/b testing", "ab testing", "split testing", "hypothesis testing"],
            "has_ndcg": ["ndcg"],
            "has_map_metric": ["mean average precision", " map ", " map"],
            "has_mrr": ["mrr", "mean reciprocal rank"],
            "has_recruiting_tech": ["recruiting", "ats", "applicant tracking", "hiring tech"],
            "has_marketplace": ["marketplace", "e-commerce", "ecommerce", "ride-sharing"]
        }
        
        flags = {}
        for feat_name, kws in keywords.items():
            flags[feat_name] = any(kw in cleaned for kw in kws)
            
        return flags

    def parse_date(self, date_str: Optional[str]) -> datetime:
        if not date_str:
            return self.ref_date
        try:
            return datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            return self.ref_date

    def build_features(self, cand: Dict[str, Any]) -> Dict[str, Any]:
        """
        Main orchestration function. Builds a complete feature dictionary for a candidate.
        """
        profile = cand.get("profile") or {}
        career = cand.get("career_history") or []
        skills = cand.get("skills") or []
        signals = cand.get("redrob_signals") or {}
        candidate_id = cand.get("candidate_id") or ""
        
        # 1. Base Core Features
        current_title = profile.get("current_title") or ""
        current_company = profile.get("current_company") or ""
        location = profile.get("location") or ""
        years_of_experience = float(profile.get("years_of_experience") or 0.0)
        notice_period_days = int(signals.get("notice_period_days") or 0)
        
        # 2. Title Features
        title_feats = self.title_classifier.classify_title(current_title)
        
        # 3. Company Features
        company_feats = self.company_mapper.classify_company(current_company)
        
        # 4. Domain Features (using profile + career + skills text blob)
        skills_text = " ".join([s.get("name") or "" for s in skills if isinstance(s, dict)])
        career_parts = []
        for j in career:
            if isinstance(j, dict):
                career_parts.append(j.get("title") or "")
                career_parts.append(j.get("company") or "")
                career_parts.append(j.get("description") or "")
        career_text = " ".join(career_parts)
        text_blob = f"{current_title} {profile.get('headline', '')} {profile.get('summary', '')} {skills_text} {career_text}"
        domain_feats = self.extract_domain_features(text_blob)
        
        # 5. Career Features
        job_count = len(career)
        total_months = sum(j.get("duration_months") or 0 for j in career if isinstance(j, dict))
        average_tenure_months = float(total_months / job_count) if job_count > 0 else 0.0
        
        # Career Span
        earliest_start = self.ref_date
        latest_end = self.ref_date
        has_dates = False
        distinct_companies_set = set()
        
        # Companies type counter in career history
        startup_count = 0
        product_count = 0
        service_count = 0
        
        # Promotion counter: track multiple roles at same company
        company_roles = {}
        
        for j in career:
            if not isinstance(j, dict):
                continue
            comp = self.company_mapper.clean_name(j.get("company") or "")
            if comp:
                distinct_companies_set.add(comp)
                company_roles[comp] = company_roles.get(comp, 0) + 1
                
                # company classification of history
                j_class = self.company_mapper.classify_company(comp)
                if j_class["company_type"] == "Startup":
                    startup_count += 1
                elif j_class["company_type"] == "Product":
                    product_count += 1
                elif j_class["company_type"] == "Service":
                    service_count += 1
                    
            start_s = j.get("start_date")
            end_s = j.get("end_date")
            is_curr = j.get("is_current")
            
            if start_s:
                s_dt = self.parse_date(start_s)
                e_dt = self.parse_date(end_s) if not is_curr else self.ref_date
                
                if s_dt < earliest_start:
                    earliest_start = s_dt
                    has_dates = True
                if e_dt > latest_end:
                    latest_end = e_dt
                    has_dates = True
                    
        career_span_years = float((latest_end - earliest_start).days / 365.25) if has_dates else 0.0
        distinct_companies = len(distinct_companies_set)
        
        # Promotion count is the sum of (roles_at_company - 1) for all companies
        promotion_count = sum(max(0, count - 1) for count in company_roles.values())
        
        career_feats = {
            "job_count": int(job_count),
            "average_tenure_months": float(average_tenure_months),
            "career_span_years": float(career_span_years),
            "promotion_count": int(promotion_count),
            "distinct_companies": int(distinct_companies),
            "startup_experience_count": int(startup_count),
            "product_company_count": int(product_count),
            "service_company_count": int(service_count)
        }
        
        # 6. Location Features
        loc_feats = self.location_mapper.parse_location(location, profile.get("country"), signals)
        
        # 7. Availability Features
        # notice_score: shorter notice period = higher score
        if notice_period_days <= 15:
            notice_score = 1.0
        elif notice_period_days <= 30:
            notice_score = 0.8
        elif notice_period_days <= 60:
            notice_score = 0.5
        elif notice_period_days <= 90:
            notice_score = 0.2
        else:
            notice_score = 0.0
            
        response_rate = float(signals.get("recruiter_response_rate") or 1.0)
        
        # activity_score based on last_active_date
        last_active = signals.get("last_active_date")
        if last_active:
            try:
                la_dt = datetime.strptime(last_active, "%Y-%m-%d")
                active_days_ago = (self.ref_date - la_dt).days
                if active_days_ago <= 15:
                    activity_score = 10.0
                elif active_days_ago <= 45:
                    activity_score = 8.0
                elif active_days_ago <= 90:
                    activity_score = 5.0
                elif active_days_ago <= 180:
                    activity_score = 3.0
                else:
                    activity_score = 1.0
            except ValueError:
                activity_score = 5.0
        else:
            activity_score = 5.0
            
        # engagement_score: completeness, connections, endorsements
        completeness = float(signals.get("profile_completeness_score") or 50.0)
        connections = int(signals.get("connection_count") or 0)
        endorsements = int(signals.get("endorsements_received") or 0)
        engagement_score = float((completeness / 10.0) + (np.log1p(connections) * 1.5) + (np.log1p(endorsements) * 1.0))
        
        # job_seeking_score: open_to_work, applications, saved
        open_to_work = bool(signals.get("open_to_work_flag"))
        apps = int(signals.get("applications_submitted_30d") or 0)
        saved = int(signals.get("saved_by_recruiters_30d") or 0)
        job_seeking_score = float((5.0 if open_to_work else 0.0) + (np.log1p(apps) * 2.0) + (np.log1p(saved) * 1.5))
        
        avail_feats = {
            "notice_period_days": int(notice_period_days),
            "notice_score": float(notice_score),
            "response_rate": float(response_rate),
            "activity_score": float(activity_score),
            "engagement_score": float(engagement_score),
            "job_seeking_score": float(job_seeking_score)
        }
        
        # 8. Honeypot Features
        hp_feats = self.honeypot_detector.analyze_honeypots(cand)
        
        # Combine all features
        features = {
            "candidate_id": candidate_id,
            "current_title": current_title,
            "current_company": current_company,
            "location": location,
            "years_of_experience": float(years_of_experience)
        }
        features.update(title_feats)
        features.update(company_feats)
        features.update(domain_feats)
        features.update(career_feats)
        features.update(loc_feats)
        features.update(avail_feats)
        features.update(hp_feats)
        
        return features
