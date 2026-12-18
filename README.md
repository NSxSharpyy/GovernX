# GovernX — Automated NIST CSF 2.0 Compliance Engine

## Git Workflow & Branch Rules
- `main`: Production-ready releases only (Protected — PR + Team Lead approval required).
- `dev`: Integration branch where all completed features merge first.
- Feature branches (branch off `dev`):
  - `feat/ingestion` (Member 1 — Cloud & Telemetry Collectors)
  - `feat/nist-ontology` (Member 2 — NIST CSF 2.0 Taxonomy & Scoring Engine)
  - `feat/backend-api` (Member 3 — FastAPI & PDF Report Generator)
  - `feat/risk-quant` (Member 4 — FAIR / Monte Carlo Financial Risk Engine)
  - `feat/frontend-ui` (Member 5 — React Dashboard & Pillar Views)
  - `feat/analytics-viz` (Member 6 — Radar Charts & Executive Visuals)
