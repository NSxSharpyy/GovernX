import json
from pathlib import Path

def test_control_weights():
    full = json.loads(Path("engine/nist_mapping/full_mapping_matrix.json").read_text())
    cw = json.loads(Path("engine/nist_mapping/control_weights.json").read_text())
    assert cw["total_weighted_controls"] == len(full["rules"]) == 33
    w_map = {c["check_id"]: c for c in cw["controls"]}
    assert w_map["AWS_IAM_MFA_ENABLED"]["effective_weight"] == 12.5
    assert w_map["AWS_S3_BUCKET_PUBLIC_ACCESS"]["effective_weight"] == 8.4
    assert w_map["AWS_S3_BUCKET_DEFAULT_ENCRYPTION"]["effective_weight"] == 7.0
    assert w_map["AWS_S3_BUCKET_INVENTORY"]["effective_weight"] == 4.0
    for c in cw["controls"]:
        assert c["effective_weight"] >= 1.5
    print("CONTROL WEIGHTS & S3 WEIGHT ASSERTIONS PASSED (33/33)!")

if __name__ == "__main__":
    test_control_weights()
