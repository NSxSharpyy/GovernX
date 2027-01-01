from engine.nist_mapping.maturity_scorer import MaturityScorer

class RemediationPrioritizer:
    def __init__(self, base_dir: str = "engine/nist_mapping"):
        self.scorer = MaturityScorer(base_dir)
        self.multipliers = self.scorer.multipliers

    def prioritize(self, payload: dict) -> dict:
        mapped = self.scorer.mapper.map_telemetry(payload)
        evals = mapped["evaluations"]
        total_w = sum(e["effective_weight"] for e in evals)
        gaps = []
        for e in evals:
            credit = self.multipliers.get(e["status"], 0.0)
            if credit >= 1.0:
                continue
            gap_w = round(e["effective_weight"] * (1.0 - credit), 2)
            lift = round((gap_w / total_w) * 100, 2) if total_w > 0 else 0.0
            gaps.append({
                "check_id": e["check_id"], "resource_id": e["resource_id"], "status": e["status"],
                "function_id": e["function_id"], "category_id": e["category_id"], "subcategory_id": e["subcategory_id"],
                "effective_weight": e["effective_weight"], "gap_weight": gap_w, "projected_overall_lift": lift
            })
        gaps.sort(key=lambda x: (-x["gap_weight"], x["check_id"], x["resource_id"]))
        for idx, g in enumerate(gaps, 1):
            g["priority_rank"] = idx
        return {"scan_id": mapped["scan_id"], "organization_id": mapped["organization_id"], "total_actionable_gaps": len(gaps), "remediation_queue": gaps}
