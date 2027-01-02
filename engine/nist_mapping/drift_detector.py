from engine.nist_mapping.maturity_scorer import MaturityScorer
RANK = {"FAIL": 0, "WARNING": 1, "PASS": 2}

class DriftDetector:
    def __init__(self, base_dir: str = "engine/nist_mapping"):
        self.scorer = MaturityScorer(base_dir)

    def compare_scans(self, base_p: dict, curr_p: dict) -> dict:
        bs, cs = self.scorer.score_payload(base_p), self.scorer.score_payload(curr_p)
        be = {(e["check_id"], e["resource_id"]): e for e in self.scorer.mapper.map_telemetry(base_p)["evaluations"]}
        ce = {(e["check_id"], e["resource_id"]): e for e in self.scorer.mapper.map_telemetry(curr_p)["evaluations"]}
        reg, rem, new_ex = [], [], []
        for k, c in ce.items():
            if k not in be:
                if c["status"] in ("FAIL", "WARNING"): new_ex.append({"check_id": c["check_id"], "resource_id": c["resource_id"], "status": c["status"], "effective_weight": c["effective_weight"]})
                continue
            p = be[k]
            item = {"check_id": c["check_id"], "resource_id": c["resource_id"], "from": p["status"], "to": c["status"], "effective_weight": c["effective_weight"]}
            if RANK[c["status"]] < RANK[p["status"]]: reg.append(item)
            elif RANK[c["status"]] > RANK[p["status"]]: rem.append(item)
        bv, cv = bs["overall"]["score"] or 0.0, cs["overall"]["score"] or 0.0
        return {"baseline_scan_id": bs["scan_id"], "current_scan_id": cs["scan_id"], "overall_score_delta": round(cv - bv, 2), "tier_transition": {"from": bs["overall"]["tier_label"], "to": cs["overall"]["tier_label"]}, "regressions": reg, "remediated": rem, "new_exposures": new_ex}
