# GovernX - System Architecture Specification

## 1. Project Overview

GovernX is an automated cybersecurity compliance and risk assessment platform based on NIST Cybersecurity Framework (CSF) 2.0. It collects 
infrastructure data, evaluates security posture, estimates financial risk and presents results through an executive dashboard.

## 2. High-Level System Architecture

```mermaid
flowchart TD
    A["AWS Infrastructure"] --> C["Cloud Ingestion Layer"]
    B["Active Directory"] --> C
    C --> D["FastAPI Backend"]
    D --> E["Data Validation and Normalization"]
    E --> F["NIST CSF 2.0 Assessment Engine"]
    F --> G["Six CSF Functions"]
    G --> H["Compliance Score and Maturity Tier"]
    H --> I["Monte Carlo Risk Engine"]
    I --> J["Financial Risk Metrics"]
    H --> K["Dashboard API"]
    J --> K
    K --> L["React Frontend"]
    L --> M["Executive Dashboard"]
    M --> N["Radar Chart and Tier Gauge"]
    M --> O["Risk and Compliance Charts"]
    M --> P["Reports and PDF Export"]



```

## 3. Architecture Components

### 3.1 Data Sources
- AWS infrastructure and security configurations.
- Active Directory identity and access information.
- Organizational security and compliance data.

### 3.2 Cloud Ingestion Layer
- Collect infrastructure configuration data.
- Forward collected information to the backend.
- Handle ingestion errors and maintain data consistency.

### 3.3 FastAPI Backend
- Provide REST API endpoints.
- Validate incoming data.
- Process assessment requests.
- Return compliance and financial risk results.

### 3.4 NIST CSF 2.0 Assessment Engine
- Evaluate Govern, Identify, Protect, Detect, Respond and Recover.
- Generate function-level compliance scores.
- Calculate overall compliance and maturity profiles.

### 3.5 Monte Carlo Risk Engine
- Simulate potential financial losses.
- Generate loss distributions.
- Estimate financial risk metrics.

### 3.6 React Frontend
- NIST maturity radar chart.
- Executive maturity tier gauge.
- Financial risk charts.
- Historical compliance trends.

## 4. End-to-End Data Flow

1. AWS and Active Directory provide infrastructure information.
2. Cloud ingestion collects the required data.
3. FastAPI receives and validates the information.
4. NIST assessment evaluates security posture.
5. Compliance scores and maturity profiles are generated.
6. Monte Carlo simulation estimates financial losses.
7. Backend APIs provide processed results to React.
8. The executive dashboard displays compliance and risk insights.

## 5. Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React.js |
| Data Visualization | Recharts |
| Backend API | FastAPI |
| Assessment Framework | NIST CSF 2.0 |
| Risk Analysis | Monte Carlo Simulation |
| Cloud Data Source | AWS |
| Identity Data Source | Active Directory |
| Testing | Pytest / Playwright |
| Version Control | Git / GitHub |

## 6. Security Considerations

- Use secure authentication and authorization.
- Apply role-based access control (RBAC).
- Validate incoming data.
- Protect sensitive infrastructure information.
- Use secure API communication.
- Maintain audit logs.

## 7. Design Considerations

- Modular architecture.
- Separation of ingestion, processing and presentation.
- Scalable backend APIs.
- Consistent data formats.
- Responsive dashboard visualizations.
- Error handling across components.

## 8. Scope and Implementation Notes

This document describes the planned high-level architecture. Actual integrations and API capabilities depend on implementation by the respective project team members. Frontend mock datasets are illustrative, not real organizational data.

## 9. Expected Outcome

GovernX aims to provide a centralized view of cybersecurity compliance, organizational maturity and financial risk through infrastructure monitoring, NIST CSF 2.0 assessment, risk simulation and executive reporting.
