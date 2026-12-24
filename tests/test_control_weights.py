import json
from pathlib import Path

def test_control_weights():
    full = json.loads(Path("engine/nist_mapping/full_mapping_matrix.json").read_text())
    cw = json.loads(Path("engine/nist_mapping/control_weights.json").read_text())
    assert cw["total_weighted_controls"] == len(full["rules"]) == 24
    w_map = {c["check_id"]: c for c in cw["controls"]}
    assert w_map["AWS_IAM_MFA_ENABLED"]["effective_weight"] == 12.5
    for c in cw["controls"]:
        assert c["effective_weight"] >= 1.5
    print("2/2 ALL CONTROL WEIGHT TESTS PASSED!")

if __name__ == "__main__":
    test_control_weights()
