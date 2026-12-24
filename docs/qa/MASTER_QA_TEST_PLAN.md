# GovernX — Master QA Test Plan

**Role:** Member 6 — Frontend Data Visualization & QA / Documentation Lead  
**Project:** GovernX — Automated NIST CSF 2.0 Compliance Engine  
**Version:** 1.0  
**Status:** Draft — Test execution pending

---

## 1. Objective

Define the QA approach and test cases for validating GovernX visualizations, financial-risk charts, API integration, NIST CSF 2.0 compliance mapping, Docker release readiness, and final project deliverables.

This plan covers the Week 2 Mid-Project Mapping Audit and Week 4 Full-System QA and final review.

## 2. Scope

- Executive maturity radar chart and tier gauge.
- Loss Exceedance Curve (LEC).
- Annualized Loss Expectancy (ALE) by NIST pillar.
- Historical compliance trend chart.
- Monte Carlo financial-risk visualizations.
- Integration between AWS ingestion, backend APIs, and React frontend.
- Six NIST CSF 2.0 pillars.
- PDF export and Docker Compose release candidate.
- Responsive layouts, chart tooltips, and dashboard readability.

## 3. Test Environment

| Component | Technology / Environment |
|---|---|
| Frontend | React |
| Chart library | Recharts |
| Backend | FastAPI |
| Testing | Pytest / Playwright |
| Cloud ingestion | AWS |
| Deployment validation | Docker Compose |
| Framework | NIST CSF 2.0 |

Record the actual versions and environment details when executing tests.

## 4. Test Execution Status

All tests begin with the status **Not Run**.

| Status | Meaning |
|---|---|
| Not Run | Testing has not started |
| Pass | Actual result matches expected result |
| Fail | Actual result does not match expected result |
| Blocked | Test cannot proceed because of a dependency |

For every executed test, record the date, tester, actual result, evidence, and defect reference where applicable.

## 5. Week 2 — Financial Risk Visualizations & Mapping Audit

### 5.1 Financial Chart Validation

| Test ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| W2-01 | Verify Loss Exceedance Curve rendering | Area chart displays probability (%) against financial loss ($M) | Not Run |
| W2-02 | Verify LEC axes and labels | Probability and financial-loss axes are correctly labelled | Not Run |
| W2-03 | Verify ALE chart by NIST pillar | Stacked horizontal bars display ALE values for the relevant pillars | Not Run |
| W2-04 | Verify historical compliance trend | Line chart displays compliance scores over time | Not Run |
| W2-05 | Verify Monte Carlo chart data | Distribution and historical trend visualizations display supplied data correctly | Not Run |
| W2-06 | Verify chart tooltips | Tooltips show the correct values for the selected data points | Not Run |

### 5.2 API and Data Integration

| Test ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| W2-07 | Connect financial charts to the live API | Charts receive and display valid API data | Not Run |
| W2-08 | Verify Monte Carlo engine integration | Financial-risk chart values correspond to supplied engine responses | Not Run |
| W2-09 | Verify API error handling | Failed or unavailable API responses do not break the dashboard | Not Run |
| W2-10 | Verify loading and empty states | Appropriate loading and empty-data states are displayed | Not Run |

### 5.3 Mid-Project NIST Mapping Audit

| Test ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| W2-11 | Verify all six NIST CSF 2.0 pillars | All six pillars are represented in the dashboard and relevant visualizations | Not Run |
| W2-12 | Verify compliance mapping consistency | UI data matches the approved NIST mapping supplied by the team | Not Run |
| W2-13 | Verify UI gaps against mapping requirements | Missing or incorrectly represented items are documented | Not Run |
| W2-14 | Verify AWS configuration change impact | A relevant configuration change causes the expected NIST score update | Not Run |
| W2-15 | Verify live radar and risk chart updates | Updated backend results are reflected in the relevant charts | Not Run |
| W2-16 | Prepare Mid-Project Audit report | Findings, evidence, defects, and review outcome are documented | Not Run |

### 5.4 Integration Smoke Test

| Test ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| W2-17 | Verify AWS poller integration | Ingestion component supplies the expected configuration data | Not Run |
| W2-18 | Verify backend API integration | Backend returns the expected assessment and risk data | Not Run |
| W2-19 | Verify React chart integration | Frontend renders the received data without runtime errors | Not Run |
| W2-20 | Verify end-to-end data flow | Data flows from ingestion through backend processing to dashboard visualization | Not Run |

## 6. Week 4 — Full-System QA & Release Validation

### 6.1 Docker Release Candidate QA

| Test ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| W4-01 | Start the project in a clean environment using Docker Compose | Required services start successfully | Not Run |
| W4-02 | Verify dashboard loading | Dashboard opens without critical runtime errors | Not Run |
| W4-03 | Verify all integrated charts | No broken or missing charts | Not Run |
| W4-04 | Verify backend API availability | Required APIs respond as expected | Not Run |
| W4-05 | Verify responsive rendering | Dashboard and charts remain usable across supported screen sizes | Not Run |
| W4-06 | Verify interactive chart tooltips | Tooltips display correct values and remain usable | Not Run |

### 6.2 Functional and Regression Testing

| Test ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| W4-07 | Verify all six NIST CSF 2.0 pillars | All pillar-related dashboard data is represented correctly | Not Run |
| W4-08 | Verify maturity and tier visualizations | Radar chart and tier gauge show the expected assessment results | Not Run |
| W4-09 | Verify Monte Carlo visualizations | Financial-risk charts display the supplied calculation results correctly | Not Run |
| W4-10 | Verify API response integration | Frontend displays data consistent with backend responses | Not Run |
| W4-11 | Verify score calculation consistency | Displayed scores match approved backend results | Not Run |
| W4-12 | Verify PDF export endpoint | PDF export works and produces the expected report | Not Run |
| W4-13 | Verify PDF report accuracy | Exported report values and charts align with dashboard data | Not Run |
| W4-14 | Run regression tests | Existing dashboard and chart functionality remains operational | Not Run |

### 6.3 Documentation and Final Demonstration

| Test ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| W4-15 | Review technical report | Architecture, NIST CSF 2.0, and Monte Carlo sections are documented | Not Run |
| W4-16 | Review installation and user guide | Installation, Docker startup, and dashboard usage instructions are clear | Not Run |
| W4-17 | Review executive presentation | Business impact, NIST coverage, and ROI are presented clearly | Not Run |
| W4-18 | Verify integrated project documentation | Technical contributions from all members are incorporated | Not Run |
| W4-19 | Conduct full-team demo rehearsal | Demonstration runs in the planned sequence | Not Run |
| W4-20 | Verify backup screenshots and recordings | Backup evidence is available for the demonstration | Not Run |
| W4-21 | Conduct final board review | Visualizations, QA metrics, and deliverables are ready for presentation | Not Run |

## 7. Defect Reporting Template

For every failed or blocked test, record:

- Defect ID:
- Related Test ID:
- Title:
- Environment:
- Steps to reproduce:
- Expected result:
- Actual result:
- Severity:
- Evidence / Screenshot:
- Assigned team member:
- Current status:

## 8. Evidence and Sign-Off

Maintain evidence for executed tests, including screenshots, API responses, test logs, and exported reports where applicable.

### Review Sign-Off

| Responsibility | Name | Date | Signature / Approval |
|---|---|---|---|
| QA / Documentation Lead | Member 6 | Pending | Pending |
| Frontend Review | Member 5 | Pending | Pending |
| Risk Data Review | Member 4 | Pending | Pending |
| Project Lead | Pending | Pending | Pending |

---

**Document owner:** Member 6 — Frontend Data Visualization & QA / Documentation Lead  
**Note:** Test cases are planned, not executed. Update each status only after verification and evidence collection.
