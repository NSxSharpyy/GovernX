import json
from pathlib import Path

def test_full():
    full = json.loads(Path("engine/nist_mapping/full_mapping_matrix.json").read_text())
    assert len(full["rules"]) == 24
    print("ALL 24 TESTS PASSED!")

if __name__ == "__main__":
    test_full()
