import json
from pathlib import Path
from engine.nist_mapping.maturity_scorer import MaturityScorer

def test_maturity_scorer():
    scorer = MaturityScorer()
    sample = json.loads(Path("docs/schemas/sample_telemetry.json").read_text())
    res = scorer.score_payload(sample)
    assert res["overall"]["score"] == 40.19
    assert res["overall"]["tier"] == 2
    assert res["pillars"]["PR"]["tier_label"] == "Risk Informed"
    assert res["pillars"]["DE"]["tier_label"] == "NO_TELEMETRY"
    assert res["collection_gaps"] == 1
    print("3/3 DAY 9 WEIGHTED MATURITY SCORER PASSED! Score:", res["overall"]["score"], "Tier:", res["overall"]["tier_label"])

if __name__ == "__main__":
    test_maturity_scorer()
