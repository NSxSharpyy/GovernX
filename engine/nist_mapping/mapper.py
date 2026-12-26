import json
from pathlib import Path

class MappingEngine:
    def __init__(self, base_dir: str = "engine/nist_mapping"):
        b = Path(base_dir)
        self.core = json.loads((b / "nist_csf2_core.json").read_text())
        matrix = json.loads((b / "full_mapping_matrix.json").read_text())
        weights = json.loads((b / "control_weights.json").read_text())
        self.rules = {r["check_id"]: r for r in matrix["rules"]}
        self.weights = {c["check_id"]: c for c in weights["controls"]}

    def map_telemetry(self, payload: dict) -> dict:
        assert payload.get("schema_version") == "1.0.1", "Unsupported schema_version"
        mapped, unmapped, errors = [], [], []
        for f in payload.get("findings", []):
            cid = f["check_id"]
            if cid not in self.rules:
                unmapped.append(cid)
                continue
            if f["status"] == "ERROR":
                errors.append(f)
                continue
            rule = self.rules[cid]
            w = self.weights[cid]
            mapped.append({
                "check_id": cid, "resource_id": f["resource_id"], "status": f["status"],
                "function_id": rule["function_id"], "category_id": rule["category_id"],
                "subcategory_id": rule["subcategory_id"], "effective_weight": w["effective_weight"]
            })
        return {"scan_id": payload["scan_id"], "organization_id": payload["organization_id"], "mapped_count": len(mapped), "error_count": len(errors), "unmapped_checks": unmapped, "evaluations": mapped}
