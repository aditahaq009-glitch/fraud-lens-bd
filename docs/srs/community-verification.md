# SRS — Community Verification

## 1. Purpose

The Community Verification module allows authenticated
users to assess scam reports using supporting evidence
while maintaining privacy, accountability and fairness.

Community votes represent credibility assessments,
not proof of fraud.

## 2. Functional Requirements

| ID | Requirement | Status |
|---|---|---|
| FR-CV-01 | Users shall explicitly consent to sharing report evidence. | Implemented |
| FR-CV-02 | Report evidence shall remain private by default. | Implemented |
| FR-CV-03 | Authenticated users shall be able to retrieve shared report evidence. | Implemented |
| FR-CV-04 | Unauthorized users shall be prevented from accessing private evidence. | Implemented |
| FR-CV-05 | Users shall be able to vote Credible or Suspicious. | Implemented |
| FR-CV-06 | New votes shall require 1–5 supporting evidence files. | Implemented |
| FR-CV-07 | Users shall not vote on their own reports. | Implemented |
| FR-CV-08 | Users shall not vote more than once per report. | Implemented |
| FR-CV-09 | The system shall validate voting evidence ownership. | Implemented |
| FR-CV-10 | The system shall reject duplicate evidence attachments within a vote. | Implemented |
| FR-CV-11 | The system shall reject missing supporting evidence files. | Implemented |
| FR-CV-12 | The system shall display community vote counts. | Implemented |
| FR-CV-13 | Votes and associated evidence references shall be stored persistently. | Implemented |
| FR-CV-14 | Community votes shall not automatically determine report status. | Implemented |
| FR-CV-15 | The system shall calculate reporter trust scores. | Implemented |
| FR-CV-16 | Moderators shall review evidence and determine report status. | Implemented |

## 3. Non-Functional Requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-CV-01 | Security | Voting and evidence retrieval shall require authentication. |
| NFR-CV-02 | Privacy | Private evidence shall be restricted to owners and moderators. |
| NFR-CV-03 | Integrity | Database constraints shall prevent duplicate votes. |
| NFR-CV-04 | Privacy | Evidence filenames and uploader identities shall not be exposed through community evidence listings. |
| NFR-CV-05 | Security | Evidence retrieval shall use report-specific authorization checks. |
| NFR-CV-06 | Usability | The interface shall display appropriate success and error messages. |
| NFR-CV-07 | Privacy | Shared evidence downloads shall use private, no-store cache directives. |
| NFR-CV-08 | Compatibility | Database migrations shall preserve existing reports and votes. |

## 4. Data Model

### ScamReport — New Attribute

| Attribute | Type | Constraint |
|---|---|---|
| share_evidence | Boolean | Not null, default false |

### VerificationVote

| Attribute | Type | Constraint |
|---|---|---|
| id | UUID | Primary key |
| report_id | UUID | Foreign key, not null |
| user_id | UUID | Foreign key, not null |
| vote_type | String(20) | Credible or suspicious |
| evidence_files | JSON | List of supporting evidence filenames |
| created_at | DateTime | Not null |

Unique constraint: report_id and user_id.

### Relationships

- One user may submit multiple verification votes.
- One report may receive multiple verification votes.
- Each verification vote belongs to exactly one user
  and one report.
- Each new vote references one to five evidence files
  owned by its voter.

## 5. API Interfaces

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /reports/{report_id}/evidence | List authorized report evidence |
| GET | /reports/{report_id}/evidence/{evidence_id} | Retrieve authorized report evidence |
| POST | /evidence/upload | Upload supporting evidence |
| POST | /reports/{report_id}/vote | Submit evidence-backed vote |
| GET | /reports/{report_id}/votes | Retrieve community vote counts |

## 6. Access Control

| Actor | Shared Report Evidence | Others' Private Evidence | Vote |
|---|---|---|---|
| Guest | No | No | No |
| Registered User | Yes | No | Yes |
| Report Owner | Yes | No | Not on own report |
| Moderator | Yes | Yes | Subject to voting rules |

## 7. Verification Workflow

1. User submits a report with optional sharing consent.
2. Authenticated reviewers inspect available shared evidence.
3. Reviewer selects supporting evidence for their assessment.
4. The system validates and uploads the evidence.
5. Reviewer submits a Credible or Suspicious vote.
6. The backend validates ownership and voting eligibility.
7. The vote and evidence references are stored.
8. Community vote counts are updated.
9. Final verification remains subject to moderator review.

## 8. Testing Summary

Testing date: 6 December 2026.

- Automated community verification tests: 27 passed.
- Complete backend regression suite: 97 passed.
- Failed tests: 0.
- Frontend production build: Successful.
- Static page generation: 15/15.

Manual testing confirmed evidence sharing, private
evidence rejection, successful voting, duplicate-voting
prevention, self-voting prevention and PostgreSQL
vote evidence persistence.

## 9. Current Limitations

- Legacy votes without evidence remain in vote counts.
- Failed voting attempts may leave unused uploaded files.
- Automatic sensitive-information redaction is not implemented.
- Shared evidence can be retained by authorized downloaders.
- Evidence relevance and authenticity require moderator review.
- Automated database integration tests are pending.
- Dispute resolution and appeals are pending.
- AI-assisted moderation is pending.
- Personal trust-score display requires profile integration.
- Users cannot yet identify their own reports through a
  dedicated account page.

## 10. Testing Reference

See ../testing/community-verification-test-report.md.
## 11. Moderation and Trust Extension

Updated: 6 December 2026.

Community verification now integrates with moderator
decisions, reporter trust scoring and moderation
audit history.

See:
- [Moderation and Trust SRS](moderation-and-trust.md)
- [Moderation Testing Report](../testing/moderation-test-report.md)

Latest regression results: 132 tests passed, 0 failed.