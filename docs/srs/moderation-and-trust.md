# SRS — Moderation and Reporter Trust

## 1. Purpose

The Moderation and Reporter Trust module enables
authorized moderators to investigate scam reports,
review supporting evidence, make accountable decisions
and maintain an auditable verification history.

Reporter trust scores reflect previous moderated
report outcomes rather than community popularity.

## 2. Functional Requirements

| ID | Requirement | Status |
|---|---|---|
| FR-MD-01 | The system shall restrict moderation functionality to authorized moderators. | Implemented |
| FR-MD-02 | Moderators shall be able to retrieve unverified reports. | Implemented |
| FR-MD-03 | Moderators shall be able to inspect original report evidence. | Implemented |
| FR-MD-04 | Moderators shall be able to inspect community voting evidence. | Implemented |
| FR-MD-05 | Moderators shall be able to verify reports. | Implemented |
| FR-MD-06 | Moderators shall be able to dismiss reports. | Implemented |
| FR-MD-07 | Moderation decisions shall require a justification of 10–2000 characters. | Implemented |
| FR-MD-08 | Moderators shall not moderate their own reports. | Implemented |
| FR-MD-09 | The system shall maintain a moderation audit trail. | Implemented |
| FR-MD-10 | Moderators shall be able to retrieve decision history. | Implemented |
| FR-MD-11 | The system shall dynamically calculate reporter trust scores. | Implemented |
| FR-MD-12 | Authenticated users shall be able to retrieve their own trust scores. | Implemented |
| FR-MD-13 | Moderators shall be able to view reporter trust scores during investigations. | Implemented |
| FR-MD-14 | The system shall provide a moderator review dashboard. | Implemented |
| FR-MD-15 | Moderator navigation shall be visible only to moderator accounts. | Implemented |
| FR-MD-16 | Community votes shall not automatically determine moderation outcomes. | Implemented |
| FR-MD-17 | Moderators shall be able to resolve disputes and appeals. | Planned |
| FR-MD-18 | AI shall assist moderators with evidence summaries and suspicious-report flags. | Planned |

## 3. Non-Functional Requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-MD-01 | Security | Moderator permissions shall be enforced by the backend. |
| NFR-MD-02 | Integrity | Report status and audit records shall be committed within one transaction. |
| NFR-MD-03 | Concurrency | Row-level locking shall protect against simultaneous moderation decisions. |
| NFR-MD-04 | Accountability | Each moderation decision shall record the responsible moderator, reason and timestamp. |
| NFR-MD-05 | Fairness | Trust scores and community votes shall not independently determine report outcomes. |
| NFR-MD-06 | Privacy | Private evidence shall remain accessible only to authorized actors. |
| NFR-MD-07 | Usability | The dashboard shall provide clear validation and decision feedback. |
| NFR-MD-08 | Reliability | Failed moderation transactions shall be rolled back. |

## 4. Data Model

### ModerationDecision

| Attribute | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary key |
| report_id | UUID | Foreign key, not null |
| moderator_id | UUID | Foreign key, not null |
| previous_status | String(30) | Not null |
| new_status | String(30) | Not null |
| reason | Text | Not null |
| created_at | DateTime | Not null |

### Relationships

- One report may have multiple moderation decisions.
- One moderator may make multiple moderation decisions.
- Each decision belongs to exactly one report and
  one moderator.
- Reporter trust scores are calculated dynamically
  from existing report records.

## 5. Report Status Management

| Current Status | Next Status | Authorized Actor | Implementation |
|---|---|---|---|
| Unverified | Verified | Moderator | Implemented |
| Unverified | Dismissed | Moderator | Implemented |
| Verified | Disputed | Dispute workflow | Planned |
| Dismissed | Disputed | Appeal workflow | Planned |
| Disputed | Verified or Dismissed | Moderator | Planned |

Reviewed reports cannot be modified through the
initial moderation decision endpoint.

## 6. Reporter Trust Score

Formula:

Trust = 100 × (V + 2) / (V + D + 4)

Where:

- V = Number of currently verified reports.
- D = Number of currently dismissed reports.

The score is rounded to two decimal places.

### Scoring Rules

- Initial trust score: 50.
- Verified reports increase the score.
- Dismissed reports decrease the score.
- Pending and disputed reports are excluded.
- Community votes do not directly affect the score.
- Scores remain within the 0–100 range.
- Scores describe reporting history, not personal honesty.

### Example Calculations

| Verified | Dismissed | Trust Score |
|---:|---:|---:|
| 0 | 0 | 50 |
| 1 | 0 | 60 |
| 3 | 0 | 71.43 |
| 1 | 1 | 50 |
| 0 | 1 | 40 |
| 0 | 3 | 28.57 |

## 7. API Interfaces

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /moderation/reports | Retrieve pending review queue |
| GET | /moderation/reports/{report_id}/evidence | Inspect report and voting evidence |
| POST | /moderation/reports/{report_id}/decision | Submit moderation decision |
| GET | /moderation/reports/{report_id}/history | Retrieve moderation history |
| GET | /moderation/trust/me | Retrieve personal trust score |

## 8. Moderation Workflow

1. Moderator authenticates.
2. The backend validates the moderator role.
3. Moderator selects an unverified report.
4. Report details, trust score and vote counts are displayed.
5. Moderator inspects available supporting evidence.
6. Moderator selects Verified or Dismissed.
7. Moderator provides a mandatory justification.
8. The backend validates permissions and status.
9. Report status and audit record are committed.
10. The review queue is refreshed.
11. Reporter trust is recalculated when requested.

## 9. Testing Summary

Testing date: 6 December 2026.

- New moderation and trust-score tests: 35 passed.
- Complete backend regression suite: 132 passed.
- Failed tests: 0.
- Frontend production build: Successful.
- Static pages generated: 16/16.

Manual testing confirmed moderator authorization,
evidence inspection, verification, dismissal, audit
history and dynamic trust-score updates.

## 10. Current Limitations

- Dispute and appeal workflows are pending.
- AI-assisted moderation is pending.
- Legacy reports may lack registered evidence or owners.
- Historical reports cannot yet be independently
  browsed through the moderator dashboard.
- Automated PostgreSQL integration testing is pending.
- Trust scores are calculated using current report
  statuses rather than a separate historical ledger.
- Pagination and database query optimization are pending.
- Personal trust-score display requires profile integration.
- Evidence authenticity requires human assessment.
- Scrollable queue behaviour requires visual confirmation.

## 11. Testing Reference

See ../testing/moderation-test-report.md.
