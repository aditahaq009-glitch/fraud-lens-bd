# SRS — Evidence Management

## 1. Purpose

The Evidence Management module allows authenticated
users to upload supporting evidence for scam reports
while ensuring data privacy, ownership validation,
and secure access.

## 2. Functional Requirements

| ID | Requirement | Status |
|---|---|---|
| FR-EV-01 | The system shall allow authenticated users to upload evidence. | Implemented |
| FR-EV-02 | The system shall accept PNG, JPG and PDF files. | Implemented |
| FR-EV-03 | The system shall restrict each evidence file to 5 MB. | Implemented |
| FR-EV-04 | The system shall validate file signatures before accepting evidence. | Implemented |
| FR-EV-05 | The system shall associate uploaded evidence with its owner. | Implemented |
| FR-EV-06 | The system shall prevent users from attaching evidence owned by another user. | Implemented |
| FR-EV-07 | The system shall allow evidence owners to retrieve their uploaded files. | Implemented |
| FR-EV-08 | The system shall allow moderators to retrieve evidence for investigation. | Implemented |
| FR-EV-09 | The system shall prevent unauthorized evidence retrieval. | Implemented |
| FR-EV-10 | The system shall return an appropriate error when evidence is unavailable. | Implemented |

## 3. Non-Functional Requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-EV-01 | Security | Evidence access shall require authentication and authorization. |
| NFR-EV-02 | Privacy | Raw evidence shall not be publicly accessible. |
| NFR-EV-03 | Integrity | Evidence ownership and metadata shall be stored in PostgreSQL. |
| NFR-EV-04 | Reliability | Uploaded files shall be removed if database registration fails. |
| NFR-EV-05 | Privacy | Evidence responses shall prevent client-side caching using private, no-store directives. |

## 4. Data Model

### Evidence Entity

| Attribute | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary key |
| user_id | UUID | Foreign key, Not null |
| filename | String(255) | Unique, Not null |
| original_name | String(255) | Not null |
| content_type | String(100) | Not null |
| file_size | Integer | Not null |
| created_at | DateTime | Not null |

### Relationships

- One User may own zero or many Evidence records.
- Each Evidence record belongs to exactly one User.
- Scam reports reference uploaded evidence through
  stored filenames in the evidence_files attribute.

## 5. External Interfaces

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /evidence/upload | Upload evidence |
| GET | /evidence/{evidence_id} | Retrieve authorized evidence |
| POST | /reports | Submit report with validated evidence |

## 6. Access Control

| Actor | Upload | Retrieve Own | Retrieve Shared | Retrieve Others' Private |
|---|---|---|---|---|
| Guest | No | No | No | No |
| Registered User | Yes | Yes | Yes | No |
| Moderator | Yes | Yes | Yes | Yes |

## 7. Requirements Traceability Matrix

| Requirement | Test Cases | Result |
|---|---|---|
| FR-EV-01 | EV-01 | Pass (positive case) |
| FR-EV-02 | EV-01, EV-02 | Pass (PNG and unsupported type) |
| FR-EV-03 | EV-04, EV-05, EV-06 | Pass |
| FR-EV-04 | EV-03 | Pass |
| FR-EV-05 | EV-01 | Pass |
| FR-EV-06 | EV-13 | Pass |
| FR-EV-07 | EV-08 | Pass |
| FR-EV-08 | EV-10 | Pass |
| FR-EV-09 | EV-07, EV-09 | Pass |
| FR-EV-10 | EV-11, EV-12 | Pass |
| NFR-EV-01 | EV-07, EV-08, EV-09, EV-10 | Pass |
| NFR-EV-02 | EV-07, EV-09 | Pass |
| NFR-EV-03 | EV-01, Manual database check | Pass |
| NFR-EV-04 | Database failure recovery test | Pending |
| NFR-EV-05 | EV-08 | Pass |

## 8. Current Limitations

- Legacy evidence files lack ownership metadata.
- Automated database integration tests are pending.
- JPG and PDF acceptance require additional tests.
- Unauthenticated upload rejection requires a test.
- Community evidence access requires explicit sharing
  consent and authentication.
- Automatic sensitive-information redaction is pending.
- Failed voting attempts may leave unused evidence files.

## 9. Testing Reference

See [Evidence Testing Report](../testing/evidence-test-report.md).

All 13 evidence management tests passed on
5 December 2026.
## 10. Community Verification Extension

Updated: 6 December 2026.

Evidence management now supports consent-based community
evidence sharing and evidence-backed voting.

See:
- [Community Verification SRS](community-verification.md)
- [Community Verification Testing Report](../testing/community-verification-test-report.md)

Latest regression results: 97 tests passed, 0 failed.