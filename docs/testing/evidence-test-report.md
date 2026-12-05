# Evidence Management — Software Testing Report

## 1. Test Information

- Project: Fraud Lens BD
- Group: 06
- Section: 08
- Developer and Tester: Adita Haq
- Test Date: 5 December 2026
- Feature Branch: feature/evidence-verification
- Testing Framework: Pytest and FastAPI TestClient
- Test File: backend/test_evidence.py
- Environment: Windows, Python 3.13, PostgreSQL

## 2. Testing Objectives

- Validate evidence uploads.
- Verify file type and size restrictions.
- Ensure evidence ownership is enforced.
- Prevent unauthorized evidence access and attachment.
- Verify role-based access permissions.
- Detect regressions in existing functionality.

## 3. Automated Test Cases

| ID | Test Scenario | Expected | Actual | Result |
|---|---|---|---|---|
| EV-01 | Valid evidence upload | 200 | 200 | Pass |
| EV-02 | Unsupported file type | 400 | 400 | Pass |
| EV-03 | Invalid file signature | 400 | 400 | Pass |
| EV-04 | File size 5 MB minus 1 byte | 200 | 200 | Pass |
| EV-05 | File size exactly 5 MB | 200 | 200 | Pass |
| EV-06 | File size 5 MB plus 1 byte | 413 | 413 | Pass |
| EV-07 | Unauthenticated evidence access | 401 | 401 | Pass |
| EV-08 | Evidence owner access | 200 | 200 | Pass |
| EV-09 | Another user accesses evidence | 403 | 403 | Pass |
| EV-10 | Moderator accesses evidence | 200 | 200 | Pass |
| EV-11 | Nonexistent evidence record | 404 | 404 | Pass |
| EV-12 | Missing physical evidence file | 404 | 404 | Pass |
| EV-13 | Unauthorized evidence attachment | 403 | 403 | Pass |

## 4. Testing Techniques

### Equivalence Partitioning

Valid and invalid file types, authenticated and
unauthenticated users, and authorized and unauthorized
users were tested.

### Boundary Value Analysis

The maximum upload size is 5,242,880 bytes.

- 5,242,879 bytes: Accepted
- 5,242,880 bytes: Accepted
- 5,242,881 bytes: Rejected

### Security Testing

Authentication, evidence ownership, moderator
permissions, and unauthorized attachment were tested.

### Integration Testing

Manual testing was performed using the frontend,
FastAPI Swagger documentation, and PostgreSQL.

Successful evidence submission, database ownership
recording, owner retrieval, and access denial for
another user were observed.

### Regression Testing

All existing automated backend tests were executed
after implementing evidence management.

## 5. Test Execution

Run from the backend directory:

    python -m pytest -v

## 6. Test Results

| Module | Passed | Failed |
|---|---|---|
| Scam Analysis | 15 | 0 |
| Entity Matching | 16 | 0 |
| Universal Search | 6 | 0 |
| Evidence Management | 13 | 0 |
| Total | 50 | 0 |

- Test success rate: 100%
- Execution time: 1.95 seconds
- Non-blocking deprecation warnings: 3

## 7. Limitations

- Automated evidence tests use mocked database sessions.
- Full automated PostgreSQL integration tests are pending.
- Legacy evidence does not have recorded ownership.
- Code coverage measurement is pending.
- GitHub Actions integration is pending.

## 8. Conclusion

All 13 evidence management tests and all 37 existing
backend tests passed. The tested evidence ownership,
file validation, and access control requirements
were satisfied.
