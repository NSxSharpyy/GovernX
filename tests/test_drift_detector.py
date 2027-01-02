from engine.nist_mapping.drift_detector import DriftDetector

def test_drift_detector():
    dd = DriftDetector()
    base = {"schema_version": "1.0.1", "scan_id": "33333333-3333-3333-3333-333333333331", "timestamp": "2027-01-01T10:00:00Z", "organization_id": "org-fintech-alpha", "environment": "production", "findings": [{"check_id": "AWS_IAM_MFA_ENABLED", "provider": "aws", "service": "IAM", "resource_id": "arn:aws:iam::123456789012:root", "status": "FAIL", "raw_severity": "CRITICAL"}, {"check_id": "AWS_S3_BUCKET_PUBLIC_ACCESS", "provider": "aws", "service": "S3", "resource_id": "arn:aws:s3:::prod-data", "status": "PASS", "raw_severity": "HIGH"}]}
    curr = {"schema_version": "1.0.1", "scan_id": "33333333-3333-3333-3333-333333333332", "timestamp": "2027-01-02T10:00:00Z", "organization_id": "org-fintech-alpha", "environment": "production", "findings": [{"check_id": "AWS_IAM_MFA_ENABLED", "provider": "aws", "service": "IAM", "resource_id": "arn:aws:iam::123456789012:root", "status": "PASS", "raw_severity": "CRITICAL"}, {"check_id": "AWS_S3_BUCKET_PUBLIC_ACCESS", "provider": "aws", "service": "S3", "resource_id": "arn:aws:s3:::prod-data", "status": "FAIL", "raw_severity": "HIGH"}, {"check_id": "AWS_S3_BUCKET_DEFAULT_ENCRYPTION", "provider": "aws", "service": "S3", "resource_id": "arn:aws:s3:::new-bucket", "status": "FAIL", "raw_severity": "HIGH"}]}
    diff = dd.compare_scans(base, curr)
    assert len(diff["remediated"]) == 1 and diff["remediated"][0]["check_id"] == "AWS_IAM_MFA_ENABLED"
    assert len(diff["regressions"]) == 1 and diff["regressions"][0]["check_id"] == "AWS_S3_BUCKET_PUBLIC_ACCESS"
    assert len(diff["new_exposures"]) == 1 and diff["new_exposures"][0]["resource_id"] == "arn:aws:s3:::new-bucket"
    assert diff["overall_score_delta"] == 4.61
    print("2/2 DAY 12 DRIFT DETECTOR PASSED! Delta: +" + str(diff["overall_score_delta"]) + "%")

if __name__ == "__main__": test_drift_detector()
