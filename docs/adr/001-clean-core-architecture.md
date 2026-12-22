# ADR 001: Side-by-Side Extension Architecture (SAP Clean Core)

- **Status:** Accepted
- **Date:** 2026-12-21

## Context
Automotive plants relying on SAP S/4HANA require real-time visibility into Tier-1 supplier delays and shop-floor incidents. Embedding custom monitoring logic or AI triage workflows directly inside the ERP core creates upgrade friction, tight coupling, and high maintenance costs.

## Decision
Implement AutoPulse Core as a decoupled side-by-side platform:
1. ERP data (`suppliers`, `purchase_orders`, `production_lines`) is consumed exclusively through versioned REST/OData-style endpoints exposed by `services/sap-mock`.
2. Operational workflows, RBAC enforcement, incident SLA tracking, and AI-assisted triage run in an independent web application (`apps/web`) backed by PostgreSQL.
3. Sensitive state changes are persisted in an append-only `audit_logs` table to support ISO/IEC 27001 traceability.

## Consequences
- **Positive:** ERP upgrades remain independent of UI, automation, and AI changes; each layer can be tested and deployed separately.
- **Negative:** Requires explicit API contract validation and resilient error handling when upstream ERP endpoints experience latency or downtime.