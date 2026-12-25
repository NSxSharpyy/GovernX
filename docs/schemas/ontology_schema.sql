-- GovernX NIST CSF 2.0 Database Ontology Schema (Day 6)
CREATE TABLE nist_functions (
    function_id VARCHAR(4) PRIMARY KEY,
    name VARCHAR(64) NOT NULL,
    description TEXT
);

CREATE TABLE nist_categories (
    category_id VARCHAR(10) PRIMARY KEY,
    function_id VARCHAR(4) NOT NULL REFERENCES nist_functions(function_id) ON DELETE CASCADE,
    name VARCHAR(128) NOT NULL
);

CREATE TABLE nist_subcategories (
    subcategory_id VARCHAR(16) PRIMARY KEY,
    category_id VARCHAR(10) NOT NULL REFERENCES nist_categories(category_id) ON DELETE CASCADE,
    title TEXT NOT NULL
);

CREATE TABLE technical_checks (
    check_id VARCHAR(64) PRIMARY KEY,
    subcategory_id VARCHAR(16) NOT NULL REFERENCES nist_subcategories(subcategory_id) ON DELETE CASCADE,
    provider VARCHAR(32) NOT NULL,
    service VARCHAR(64) NOT NULL,
    default_severity VARCHAR(16) NOT NULL,
    base_weight NUMERIC(5,2) NOT NULL,
    breach_multiplier NUMERIC(4,2) NOT NULL DEFAULT 1.00,
    effective_weight NUMERIC(6,2) NOT NULL
);

CREATE TABLE scan_evaluations (
    evaluation_id UUID PRIMARY KEY,
    scan_id UUID NOT NULL,
    organization_id VARCHAR(64) NOT NULL,
    check_id VARCHAR(64) NOT NULL REFERENCES technical_checks(check_id),
    resource_id TEXT NOT NULL,
    status VARCHAR(20) NOT NULL CHECK (status IN ('PASS', 'FAIL', 'WARNING', 'ERROR', 'NOT_APPLICABLE')),
    evaluated_at TIMESTAMPTZ NOT NULL,
    evidence JSONB DEFAULT '{}'::jsonb
);
