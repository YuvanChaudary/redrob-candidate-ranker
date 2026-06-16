# src/reasoning/reasoning_builder.py
"""
Reasoning Builder Module.
Assembles signals and interpreted phrases to generate structured reasoning objects.
Ensures deterministic, factual summary strings conforming to length and sentence limits.
"""

from typing import Dict, Any, Optional
from src.reasoning.signal_interpreter import SignalInterpreter


class ReasoningBuilder:
    def __init__(self, templates_path: Optional[str] = None):
        self.interpreter = SignalInterpreter(templates_path)
        self.templates = self.interpreter.config.get("final_summary_templates", {})

    def build_candidate_reasoning(self, row: Dict[str, Any]) -> Dict[str, Any]:
        """
        Builds the structured reasoning object for a single candidate.
        
        Args:
            row: Feature store + ranking record.
            
        Returns:
            Reasoning dictionary following output schema.
        """
        interpretation = self.interpreter.interpret_candidate(row)
        
        # Determine Python / Backend ML value
        has_ml = bool(row.get("has_ml", False))
        has_ai = bool(row.get("has_ai", False))
        has_python_kw = "python" in str(row.get("current_title", "")).lower() or \
                        "backend" in str(row.get("current_title", "")).lower()
        python_backend_val = 1.0 if (has_ml or has_ai or has_python_kw) else 0.0

        # Define priority signals list with Display Names and values
        priority_signals = [
            {
                "name": "retrieval systems experience",
                "active": interpretation["retrieval_alignment_active"],
                "value": float(row.get("retrieval_alignment", 0.0)),
                "rank": 1
            },
            {
                "name": "production ML deployment",
                "active": interpretation["production_ml_active"],
                "value": float(row.get("production_ml_signal", 0.0)),
                "rank": 2
            },
            {
                "name": "ranking/search systems",
                "active": interpretation["ranking_system_active"],
                "value": float(row.get("ranking_system_signal", 0.0)),
                "rank": 3
            },
            {
                "name": "Python/backend ML",
                "active": interpretation["python_backend_ml_active"],
                "value": python_backend_val,
                "rank": 4
            },
            {
                "name": "startup ownership signals",
                "active": interpretation["startup_mindset_active"],
                "value": float(row.get("startup_mindset_signal", 0.0)),
                "rank": 5
            },
            {
                "name": "evaluation frameworks",
                "active": float(row.get("evaluation_framework_signal", 0.0)) >= 0.4,
                "value": float(row.get("evaluation_framework_signal", 0.0)),
                "rank": 6
            }
        ]

        # Sort priority signals: active status first (True first), then rank (lower first), then value (higher first)
        sorted_signals = sorted(priority_signals, key=lambda x: (not x["active"], x["rank"], -x["value"]))
        top_signal_1 = sorted_signals[0]["name"]
        top_signal_2 = sorted_signals[1]["name"]

        # Define must-have signals display mapping
        must_haves = [
            {
                "name": "retrieval systems",
                "active": interpretation["retrieval_alignment_active"],
                "value": float(row.get("retrieval_alignment", 0.0)),
                "rank": 1
            },
            {
                "name": "ranking systems",
                "active": interpretation["ranking_system_active"],
                "value": float(row.get("ranking_system_signal", 0.0)),
                "rank": 2
            },
            {
                "name": "production ML",
                "active": interpretation["production_ml_active"],
                "value": float(row.get("production_ml_signal", 0.0)),
                "rank": 3
            },
            {
                "name": "Python development",
                "active": interpretation["python_backend_ml_active"],
                "value": python_backend_val,
                "rank": 4
            }
        ]

        # Sort must-haves: active first, then score descending, then rank (lower first)
        sorted_must_haves = sorted(must_haves, key=lambda x: (not x["active"], -x["value"], x["rank"]))
        must_have_signal = sorted_must_haves[0]["name"]

        # Build final summary string
        summary_template = self.templates.get("default", "Strong alignment with {top_signal_1} and {top_signal_2}. Matches JD requirements in {must_have_signal}, resulting in high ranking confidence.")
        final_summary = summary_template.format(
            top_signal_1=top_signal_1,
            top_signal_2=top_signal_2,
            must_have_signal=must_have_signal
        )

        # Enforce validation checks on final summary
        word_count = len(final_summary.split())
        sentences = [s.strip() for s in final_summary.split(".") if s.strip()]
        sentence_count = len(sentences)
        
        # Safety asserts/corrections if something unexpected happens
        if sentence_count > 2 or word_count > 45:
            # Revert to a hardcoded safe version
            final_summary = f"Strong alignment with {top_signal_1} and {top_signal_2}. Matches JD requirements in {must_have_signal}."

        return {
            "candidate_id": row["candidate_id"],
            "final_rank_score": float(row.get("final_rank_score", 0.0)),
            "reasoning": {
                "primary_match_reasons": interpretation["primary_match_reasons"],
                "positive_signals": interpretation["positive_signals"],
                "negative_signals": interpretation["negative_signals"]
            },
            "final_summary": final_summary,
            # Pass extra internal fields for reporting
            "_shipper_over_researcher": interpretation["shipper_over_researcher"],
            "_retrieval_active": interpretation["retrieval_alignment_active"],
            "_production_ml_active": interpretation["production_ml_active"]
        }
