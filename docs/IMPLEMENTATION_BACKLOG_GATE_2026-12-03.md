# LEADORA — Implementation Backlog Gate (2026-12-03)

## Canonical candidates
- 31 unique canonical work items.
- 65 source lineage rows preserved.
- Archive routing remains a draft pending owner approval.

## Product boundary
LEADORA owns CRM, lead generation, sales pipeline and teams, commercial orders, distribution operations, operational logistics, campaigns and growth/marketing. PAYAM capabilities are preserved as lineage here. General ledger, accounting, tax and ERP belong only to ARIANA.

## Legacy accounting containment
Any legacy accounting UI or workflow found in this repository must be reviewed and migrated by contract into ARIANA; do not delete it blindly. LEADORA must not continue to own accounting/ERP functions.

## Acceptance gates
Owner approval, versioned contracts, data/tenant isolation, authorization and audit, unit + integration + E2E tests, security negative tests, deployment/rollback instructions and owner UAT are mandatory.

## Execution status
Documentation-only commit to the existing architecture branch. No runtime behavior, production database, deployment, merge or release is changed.
