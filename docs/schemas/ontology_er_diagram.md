# GovernX — NIST CSF 2.0 Ontology Entity-Relationship Diagram

```mermaid
erDiagram
    NIST_FUNCTIONS ||--|{ NIST_CATEGORIES : contains
    NIST_CATEGORIES ||--|{ NIST_SUBCATEGORIES : breaks_into
    NIST_SUBCATEGORIES ||--|{ TECHNICAL_CHECKS : enforced_by
    TECHNICAL_CHECKS ||--o{ SCAN_EVALUATIONS : produces
    NIST_FUNCTIONS { string function_id PK string name text description }
    NIST_CATEGORIES { string category_id PK string function_id FK string name }
    NIST_SUBCATEGORIES { string subcategory_id PK string category_id FK text title }
    TECHNICAL_CHECKS { string check_id PK string subcategory_id FK string provider string service float effective_weight }
    SCAN_EVALUATIONS { uuid evaluation_id PK uuid scan_id string check_id FK string resource_id string status timestamp evaluated_at }
```
