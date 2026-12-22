import json
from pathlib import Path

def test_protect_identify_matrix_integrity():
    core = json.loads(Path("engine/nist_mapping/nist_csf2_core.json").read_text())
    matrix = json.loads(Path("engine/nist_mapping/protect_identify_rules.json").read_text())
    sample = json.loads(Path("docs/schemas/sample_telemetry.json").read_text())
    rules = matrix["rules"]
    assert len(rules) == 12
    ids = [r["check_id"] for r in rules]
    assert len(ids) == len(set(ids))
    for r in rules:
        assert r["function_id"] in ("ID", "PR")
        assert r["category_id"] in core["functions"][r["function_id"]]["categories"]
        assert r["subcategory_id"].startswith(r["category_id"] + "-")
    sample_ids = {f["check_id"] for f in sample["findings"] if f["service"] in ("IAM", "S3")}
    assert sample_ids.issubset(set(ids))
    print("3/3 ALL 12 PROTECT/IDENTIFY RULES PASSED!")

if __name__ == "__main__":
    test_protect_identify_matrix_integrity()
