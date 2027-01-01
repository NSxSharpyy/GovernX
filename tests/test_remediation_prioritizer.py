from engine.nist_mapping.remediation_prioritizer import RemediationPrioritizer

def test_remediation_prioritizer():
    rp = RemediationPrioritizer()
    payload = {
        "schema_version": "1.0.1", "scan_id": "22222222-2222-2222-2222-222222222222",
        "timestamp": "2027-01-01T14:00:00Z", "organization_id": "org-fintech-alpha", "environment": "production",
        "findings": [
            {"check_id": "AWS_ACCOUNT_SECURITY_CONTACT_CONFIGURED", "provider": "aws", "service": "Account", "resource_id": "arn:aws:account::123456789012:contact", "status": "WARNING", "raw_severity": "MEDIUM"},
            {"check_id": "AWS_IAM_MFA_ENABLED", "provider": "aws", "service": "IAM", "resource_id": "arn:aws:iam::123456789012:root", "status": "FAIL", "raw_severity": "CRITICAL"},
            {"check_id": "AWS_S3_BUCKET_PUBLIC_ACCESS", "provider": "aws", "service": "S3", "resource_id": "arn:aws:s3:::prod-logs", "status": "PASS", "raw_severity": "HIGH"},
            {"check_id": "AWS_S3_BUCKET_INVENTORY", "provider": "aws", "service": "S3", "resource_id": "arn:aws:s3:::account/123456789012/inv", "status": "ERROR", "raw_severity": "MEDIUM"}
        ]
    }
    res = rp.prioritize(payload)
    assert res["total_actionable_gaps"] == 2
    q = res["remediation_queue"]
    assert q[0]["priority_rank"] == 1 and q[0]["check_id"] == "AWS_IAM_MFA_ENABLED" and q[0]["gap_weight"] == 12.5
    assert q[1]["priority_rank"] == 2 and q[1]["check_id"] == "AWS_ACCOUNT_SECURITY_CONTACT_CONFIGURED" and q[1]["gap_weight"] == 2.0
    assert q[0]["projected_overall_lift"] == 50.2
    print("2/2 DAY 11 REMEDIATION PRIORITIZER PASSED! Top fix lift: +" + str(q[0]["projected_overall_lift"]) + "%")

if __name__ == "__main__":
    test_remediation_prioritizer()
