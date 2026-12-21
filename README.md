# GovernX — Automated NIST CSF 2.0 Compliance Engine

## Git Workflow & Branch Rules
- `main`: Production-ready releases only (Protected — PR + Team Lead approval required).
- `dev`: Integration branch where all completed features merge first.
- Feature branches (branch off `dev`):
  - `cloud-ingestion` (Member 1 — Cloud & Telemetry Collectors)
  - `nist-ontology` (Member 2 — NIST CSF 2.0 Taxonomy & Scoring Engine)
  - `backend-api` (Member 3 — FastAPI & PDF Report Generator)
  - `risk-quant` (Member 4 — FAIR / Monte Carlo Financial Risk Engine)
  - `frontend-ui` (Member 5 — React Dashboard & Pillar Views)
  - `frontend-charts` (Member 6 — Radar Charts & Executive Visuals)
