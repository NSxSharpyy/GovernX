from engine.nist_mapping.maturity_scorer import MaturityScorer

def test_govern_pillar_scoring():
    scorer = MaturityScorer()
    payload = {
        "schema_version": "1.0.1", "scan_id": "11111111-1111-1111-1111-111111111111",
        "timestamp": "2026-12-27T14:45:00Z", "organization_id": "org-fintech-alpha", "environment": "production",
        "findings": [
            {"check_id": "AWS_ORG_SCP_ROOT_GUARDRAILS_ENABLED", "provider": "aws", "service": "Organizations", "resource_id": "arn:aws:organizations::123456789012:root/r-01", "status": "PASS", "raw_severity": "CRITICAL"},
            {"check_id": "AWS_ACCOUNT_SECURITY_CONTACT_CONFIGURED", "provider": "aws", "service": "Account", "resource_id": "arn:aws:account::123456789012:account/contact", "status": "WARNING", "raw_severity": "MEDIUM"}
        ]
    }
    res = scorer.score_payload(payload)
    assert res["pillars"]["GV"]["score"] == 87.5
    assert res["pillars"]["GV"]["tier"] == 3
    print("3/3 DAY 10 GOVERN (GV) PILLAR & 30-RULE ONTOLOGY PASSED! GV Score:", res["pillars"]["GV"]["score"])

if __name__ == "__main__":
    test_govern_pillar_scoring()
