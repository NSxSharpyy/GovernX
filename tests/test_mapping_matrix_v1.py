import json
from pathlib import Path
from engine.nist_mapping.mapper import MappingEngine

def test_mapping_matrix_v1():
    eng = MappingEngine()
    sample = json.loads(Path("docs/schemas/sample_telemetry.json").read_text())
    res = eng.map_telemetry(sample)
    assert res["mapped_count"] == 2
    assert res["error_count"] == 1
    assert res["unmapped_checks"] == []
    assert res["evaluations"][0]["subcategory_id"] == "PR.AA-01"
    assert res["evaluations"][0]["effective_weight"] == 12.5
    print("2/2 WEEK 1 MAPPING MATRIX v1.0 VALIDATION PASSED!")

if __name__ == "__main__":
    test_mapping_matrix_v1()
