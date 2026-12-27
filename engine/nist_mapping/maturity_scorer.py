import json
from pathlib import Path
from engine.nist_mapping.mapper import MappingEngine

class MaturityScorer:
    def __init__(self, base_dir: str = "engine/nist_mapping"):
        b = Path(base_dir)
        self.mapper = MappingEngine(base_dir)
        self.rubric = json.loads((b / "maturity_rubric.json").read_text())
        self.multipliers = self.rubric["status_credit_multipliers"]

    def _classify_tier(self, score: float) -> tuple:
        for t in self.rubric["tiers"]:
            if t["min_score"] <= score <= t["max_score"]:
                return t["tier"], t["label"]
        return 1, "Partial"

    def _aggregate(self, items: list) -> dict:
        if not items:
            return dict(self.rubric["empty_pillar_default"])
        total_w = sum(i["effective_weight"] for i in items)
        earned_w = sum(i["effective_weight"] * self.multipliers.get(i["status"], 0.0) for i in items)
        score = round((earned_w / total_w) * 100, 2) if total_w > 0 else 0.0
        tier, label = self._classify_tier(score)
        return {"score": score, "tier": tier, "tier_label": label, "evaluated_controls": len(items)}

    def score_payload(self, payload: dict) -> dict:
        mapped = self.mapper.map_telemetry(payload)
        evals = mapped["evaluations"]
        pillars = {fid: self._aggregate([e for e in evals if e["function_id"] == fid]) for fid in self.mapper.core["functions"]}
        cats = {cid: self._aggregate([e for e in evals if e["category_id"] == cid]) for cid in {e["category_id"] for e in evals}}
        subs = {sid: self._aggregate([e for e in evals if e["subcategory_id"] == sid]) for sid in {e["subcategory_id"] for e in evals}}
        overall = self._aggregate(evals)
        return {"scan_id": mapped["scan_id"], "organization_id": mapped["organization_id"], "overall": overall, "pillars": pillars, "categories": cats, "subcategories": subs, "collection_gaps": mapped["error_count"]}
