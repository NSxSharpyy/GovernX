import json
from pathlib import Path

def test_full():
    full = json.loads(Path("engine/nist_mapping/full_mapping_matrix.json").read_text())
    assert len(full["rules"]) == 33
    r_map = {r["check_id"]: r for r in full["rules"]}
    assert r_map["AWS_S3_BUCKET_PUBLIC_ACCESS"]["subcategory_id"] == "PR.DS-01"
    assert r_map["AWS_S3_BUCKET_DEFAULT_ENCRYPTION"]["subcategory_id"] == "PR.DS-01"
    assert r_map["AWS_S3_BUCKET_INVENTORY"]["subcategory_id"] == "ID.AM-02"
    print("FULL MAPPING MATRIX & S3 MAPPING ASSERTIONS PASSED (33/33)!")

if __name__ == "__main__":
    test_full()
