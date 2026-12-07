# Moderation and Reporter Trust — Software Testing Report

## 1. Test Overview

- Project: Fraud Lens BD
- Module: Moderation and Reporter Trust
- Tested by: Adita Haq
- Testing date: 6 December 2026
- Branch: feature/trust-score-moderation
- Testing framework: Pytest and FastAPI TestClient
- Database: PostgreSQL
- Frontend: Next.js

## 2. Testing Objectives

- Validate moderator-only permissions.
- Verify report status transitions.
- Confirm moderation audit trail persistence.
- Validate reporter trust-score calculations.
- Verify secure evidence inspection.
- Test moderator dashboard functionality.
- Ensure compatibility with existing modules.

## 3. Automated Test Cases

### Moderation Decisions and Authorization

| ID | Test Case | Expected Result | Status |
|---|---|---|---|
| MD-01 | Moderator verifies report | HTTP 201 | Pass |
| MD-02 | Moderator dismisses report | HTTP 201 | Pass |
| MD-03 | Moderation audit record | Correct attributes | Pass |
| MD-04 | Regular user attempts moderation | HTTP 403 | Pass |
| MD-05 | Guest attempts moderation | HTTP 401 | Pass |
| MD-06 | Moderator reviews own report | HTTP 403 | Pass |
| MD-07 | Moderate nonexistent report | HTTP 404 | Pass |
| MD-08 | Moderate verified report | HTTP 409 | Pass |
| MD-09 | Moderate dismissed report | HTTP 409 | Pass |
| MD-10 | Moderate disputed report through initial endpoint | HTTP 409 | Pass |
| MD-11 | Invalid decision status | HTTP 422 | Pass |
| MD-12 | Short decision reason | HTTP 422 | Pass |
| MD-13 | Whitespace-only reason | HTTP 422 | Pass |
| MD-14 | Database commit failure | Rollback invoked | Pass |

### Reporter Trust Scoring

| ID | Test Case | Expected Score | Status |
|---|---|---:|---|
| MD-15 | No reports | 50.00 | Pass |
| MD-16 | One verified report | 60.00 | Pass |
| MD-17 | One dismissed report | 40.00 | Pass |
| MD-18 | Three verified reports | 71.43 | Pass |
| MD-19 | Three dismissed reports | 28.57 | Pass |
| MD-20 | One verified and one dismissed | 50.00 | Pass |
| MD-21 | Unverified and disputed reports | 50.00 | Pass |
| MD-22 | Verified report with pending reports | 60.00 | Pass |

### Additional API Tests

| ID | Test Case | Expected Result | Status |
|---|---|---|---|
| MD-23 | Regular user accesses review queue | HTTP 403 | Pass |
| MD-24 | Regular user accesses evidence inspection | HTTP 403 | Pass |
| MD-25 | Regular user accesses audit history | HTTP 403 | Pass |
| MD-26 | Guest accesses review queue | HTTP 401 | Pass |
| MD-27 | Guest accesses evidence inspection | HTTP 401 | Pass |
| MD-28 | Guest accesses audit history | HTTP 401 | Pass |
| MD-29 | Empty moderation queue | Empty list | Pass |
| MD-30 | Personal trust-score endpoint | Correct score | Pass |
| MD-31 | Guest accesses personal trust score | HTTP 401 | Pass |
| MD-32 | Inspect evidence of nonexistent report | HTTP 404 | Pass |
| MD-33 | Retrieve history of nonexistent report | HTTP 404 | Pass |
| MD-34 | Report without moderation history | Empty list | Pass |
| MD-35 | Inspect registered report evidence | HTTP 200 | Pass |

## 4. Manual Integration Testing

| ID | Test Scenario | Observed Result | Status |
|---|---|---|---|
| MT-MD-01 | Moderator retrieves review queue | HTTP 200 | Pass |
| MT-MD-02 | Regular user requests moderation queue | HTTP 403 | Pass |
| MT-MD-03 | Retrieve initial trust score | Score 50 | Pass |
| MT-MD-04 | Moderator inspects evidence metadata | HTTP 200 | Pass |
| MT-MD-05 | Moderator verifies test report | HTTP 201 | Pass |
| MT-MD-06 | Retrieve trust score after verification | Score 60 | Pass |
| MT-MD-07 | Retrieve moderation history | Decision returned | Pass |
| MT-MD-08 | Moderator dismisses test report | HTTP 201 | Pass |
| MT-MD-09 | Retrieve trust score after dismissal | Score 50 | Pass |
| MT-MD-10 | Moderator login redirect | Dashboard opened | Pass |
| MT-MD-11 | Moderator dashboard review queue | Reports displayed | Pass |
| MT-MD-12 | Select report for investigation | Details displayed | Pass |
| MT-MD-13 | View reporter trust score | Score displayed | Pass |
| MT-MD-14 | Download private evidence as moderator | File retrieved | Pass |
| MT-MD-15 | Verify report through dashboard | Status updated | Pass |
| MT-MD-16 | View decision history through dashboard | Audit record displayed | Pass |
| MT-MD-17 | Submit decision without justification | Validation popup | Pass |
| MT-MD-18 | Moderator navigation visibility | Link visible | Pass |
| MT-MD-19 | Regular user navigation visibility | Link hidden | Pass |
| MT-MD-20 | Regular user manually opens moderation page | Access denied | Pass |
| MT-MD-21 | Independently scrollable review queue | Visual verification required | Pending |

## 5. Defects Identified and Resolved

### DEF-MD-01: Moderation Route Not Found

Problem:
The moderation page was initially created outside
the Next.js app directory.

Resolution:
Moved the moderation folder into frontend/src/app.

Result:
The moderation route loads successfully.

### DEF-MD-02: Moderator Login Navigation

Problem:
Successful moderator login redirected to the homepage.

Resolution:
Added role-based login redirection and a dedicated
moderation navigation link.

Result:
Moderators can access their dashboard directly.

### DEF-MD-03: Decision Validation Feedback

Problem:
The justification validation message appeared above
the visible investigation workspace.

Resolution:
Added immediate validation feedback using a popup.

Result:
The moderator receives visible feedback when attempting
a decision without sufficient justification.

## 6. Regression Testing Results

| Module | Tests | Passed | Failed |
|---|---:|---:|---:|
| Scam analysis | 15 | 15 | 0 |
| Entity utilities | 16 | 16 | 0 |
| Evidence management | 13 | 13 | 0 |
| Search | 6 | 6 | 0 |
| Campaign detection | 20 | 20 | 0 |
| Community evidence access | 15 | 15 | 0 |
| Evidence-backed voting | 12 | 12 | 0 |
| Moderation and trust scoring | 35 | 35 | 0 |
| Total | 132 | 132 | 0 |

Automated test pass rate: 100%.

## 7. Frontend Build Verification

Command: npm run build

- Production compilation: Successful.
- TypeScript checks: Successful.
- Static pages generated: 16/16.
- Moderation route: Available.
- Build failures: None.

The existing multiple-lockfile warning remains.

## 8. Requirements Traceability

| Requirement | Test References |
|---|---|
| FR-MD-01 | MD-04, MD-05, MD-23–MD-28 |
| FR-MD-02 | MD-29, MT-MD-01 |
| FR-MD-03 | MD-35, MT-MD-04, MT-MD-14 |
| FR-MD-04 | MT-MD-04; dedicated positive automated test pending |
| FR-MD-05 | MD-01, MT-MD-05, MT-MD-15 |
| FR-MD-06 | MD-02, MT-MD-08 |
| FR-MD-07 | MD-12, MD-13, MT-MD-17 |
| FR-MD-08 | MD-06 |
| FR-MD-09 | MD-03, MT-MD-07 |
| FR-MD-10 | MD-33, MD-34, MT-MD-07 |
| FR-MD-11 | MD-15–MD-22 |
| FR-MD-12 | MD-30, MD-31 |
| FR-MD-13 | MT-MD-13 |
| FR-MD-14 | MT-MD-10–MT-MD-17 |
| FR-MD-15 | MT-MD-18, MT-MD-19 |
| FR-MD-16 | Dedicated automated test pending |
| FR-MD-17 | Planned |
| FR-MD-18 | Planned |

## 9. Known Limitations

- Automated tests use mocked database sessions.
- Real PostgreSQL transaction rollback and concurrent
  moderation require additional integration testing.
- Legacy reports may lack registered evidence or owners.
- Historical report browsing is not yet implemented.
- Personal trust-score UI requires profile integration.
- Scrollable review queue requires visual confirmation.
- Evidence authenticity requires human assessment.
- Dispute resolution and appeals remain pending.
- AI-assisted moderation remains pending.
- Existing frontend dependency vulnerabilities remain.

## 10. Conclusion

All 35 moderation and reporter trust tests passed,
along with the complete 132-test backend suite.

Twenty manual test scenarios passed, with one visual
verification pending.

The frontend production build completed successfully.
The feature is ready for pull request review, subject
to documented limitations and GitHub CI checks.
