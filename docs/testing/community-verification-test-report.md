# Community Verification — Software Testing Report

## 1. Test Overview

- Project: Fraud Lens BD
- Module: Community Verification
- Tested by: Adita Haq
- Testing dates: 5–6 December 2026
- Branch: feature/evidence-backed-voting
- Testing framework: Pytest and FastAPI TestClient
- Database: PostgreSQL
- Frontend: Next.js

## 2. Testing Objectives

- Verify secure community evidence sharing.
- Ensure private evidence remains protected.
- Validate mandatory evidence-backed voting.
- Prevent unauthorized, duplicate and self-voting.
- Confirm persistent storage of votes and evidence.
- Ensure compatibility with existing system modules.

## 3. Automated Test Cases

### Community Evidence Access

| ID | Test Case | Expected Result | Status |
|---|---|---|---|
| CV-01 | Shared evidence listing | HTTP 200 | Pass |
| CV-02 | Shared evidence download | HTTP 200 | Pass |
| CV-03 | Unauthorized private evidence listing | HTTP 403 | Pass |
| CV-04 | Unauthorized private evidence download | HTTP 403 | Pass |
| CV-05 | Unauthenticated evidence listing | HTTP 401 | Pass |
| CV-06 | Unauthenticated evidence download | HTTP 401 | Pass |
| CV-07 | Evidence listing for missing report | HTTP 404 | Pass |
| CV-08 | Evidence download for missing report | HTTP 404 | Pass |
| CV-09 | Evidence not linked to report | HTTP 404 | Pass |
| CV-10 | Missing evidence file | HTTP 404 | Pass |
| CV-11 | Owner lists private evidence | HTTP 200 | Pass |
| CV-12 | Owner downloads private evidence | HTTP 200 | Pass |
| CV-13 | Moderator lists private evidence | HTTP 200 | Pass |
| CV-14 | Moderator downloads private evidence | HTTP 200 | Pass |
| CV-15 | Report without evidence | Empty list | Pass |

### Evidence-Backed Voting

| ID | Test Case | Expected Result | Status |
|---|---|---|---|
| CV-16 | Successful evidence-backed vote | HTTP 201 | Pass |
| CV-17 | Vote without evidence field | HTTP 422 | Pass |
| CV-18 | Vote with empty evidence list | HTTP 422 | Pass |
| CV-19 | Vote with more than five attachments | HTTP 422 | Pass |
| CV-20 | Evidence owned by another user | HTTP 403 | Pass |
| CV-21 | Duplicate evidence attachments | HTTP 400 | Pass |
| CV-22 | Missing supporting evidence file | HTTP 404 | Pass |
| CV-23 | Self-voting attempt | HTTP 403 | Pass |
| CV-24 | Duplicate voting attempt | HTTP 409 | Pass |
| CV-25 | Unauthenticated voting | HTTP 401 | Pass |
| CV-26 | Voting on nonexistent report | HTTP 404 | Pass |
| CV-27 | Invalid vote type | HTTP 422 | Pass |

## 4. Manual Integration Testing

| ID | Test Scenario | Observed Result | Status |
|---|---|---|---|
| MT-01 | Default sharing consent | Checkbox unchecked | Pass |
| MT-02 | Submit report with shared evidence | Evidence available | Pass |
| MT-03 | Download evidence using another account | File retrieved successfully | Pass |
| MT-04 | Submit report with private evidence | Sharing disabled | Pass |
| MT-05 | View private evidence as another user | Privacy notice displayed | Pass |
| MT-06 | Request private evidence listing through Swagger | HTTP 403 | Pass |
| MT-07 | Vote without selecting evidence | Validation message displayed | Pass |
| MT-08 | Submit vote with supporting evidence | Vote recorded | Pass |
| MT-09 | Refresh community vote counts | Updated count displayed | Pass |
| MT-10 | Attempt duplicate vote | Vote rejected | Pass |
| MT-11 | Attempt self-voting | Vote rejected | Pass |
| MT-12 | Refresh page after successful voting | Vote count preserved | Pass |
| MT-13 | Inspect PostgreSQL vote records | Evidence references persisted | Pass |
| MT-14 | Successful vote UI feedback | Success message displayed | Pass |
| MT-15 | File input after successful vote | Input reset | Pass |

## 5. Defect Identification and Resolution

### DEF-CV-01: Stale Voting Feedback

Problem:
An earlier validation error remained visible after a
successful vote.

Resolution:
Clear previous feedback when a valid voting request
starts.

Result:
Successful voting feedback confirmed during retesting.

Status: Resolved.

### DEF-CV-02: File Input Not Resetting

Problem:
The selected filename remained visible after voting.

Resolution:
Reset selected evidence state and remount the file
input when the vote count changes.

Result:
File input reset confirmed during manual retesting.

Status: Resolved for the tested workflow.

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
| Total | 97 | 97 | 0 |

Final test execution:

97 passed, 3 warnings in 2.50s

Automated test pass rate: 100%.

## 7. Frontend Build Verification

Command: npm run build

- Production compilation: Successful.
- TypeScript checks: Successful.
- Static page generation: 15/15.
- Build failures: None.

An existing multiple-lockfile warning remains.

## 8. Requirements Traceability

| Requirement | Test References |
|---|---|
| FR-CV-01 | MT-02, MT-04 |
| FR-CV-02 | MT-01, MT-05, MT-06 |
| FR-CV-03 | CV-01, CV-02, MT-03 |
| FR-CV-04 | CV-03, CV-04, MT-06 |
| FR-CV-05 | CV-16, CV-27 |
| FR-CV-06 | CV-17, CV-18, CV-19, MT-07 |
| FR-CV-07 | CV-23, MT-11 |
| FR-CV-08 | CV-24, MT-10 |
| FR-CV-09 | CV-20 |
| FR-CV-10 | CV-21 |
| FR-CV-11 | CV-22 |
| FR-CV-12 | MT-09, MT-12 |
| FR-CV-13 | MT-12, MT-13 |
| FR-CV-14 | Implemented; dedicated status test pending |
| FR-CV-15 | Planned |
| FR-CV-16 | Planned |

## 9. Known Limitations

- Automated API tests use mocked database sessions.
- Full automated PostgreSQL integration testing is pending.
- Legacy votes without evidence remain in vote counts.
- Failed voting attempts may leave unused evidence files.
- Evidence relevance and authenticity require moderator review.
- Automatic evidence redaction is not implemented.
- Authorized users may retain downloaded shared evidence.
- Dedicated moderator review and trust scoring are pending.
- Existing frontend dependency vulnerabilities require remediation.

## 10. Conclusion

All 27 community verification automated tests and all
97 backend regression tests passed. Manual testing
confirmed the principal evidence-sharing and voting
workflows using the local PostgreSQL database.

The feature is ready for pull request review, subject
to the documented limitations and GitHub CI checks.
