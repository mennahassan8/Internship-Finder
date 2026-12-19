# Design v2 Addition — Application Withdrawal (Menna)

**Project:** Internship & Career Portal (ICP) — CSAI 203, Team 05

**Author:** Menna
**Baseline:** Extends the Design Document v1 (`../CSAI203_Design_Team05_202400939.pdf`) with the application-withdrawal design for FR-31 / UC-37.

---

## Figure 6 — Student Application Withdrawal

![Figure 6: Student Application Withdrawal](../diagrams/uc_diagram_6_application_withdrawal.svg)

*Caption:* The Student initiates `UC-37`. The system verifies application ownership and withdrawal eligibility, records the status-history entry, and creates an in-app notification for the Employer. Withdrawal is blocked if an interview is scheduled.

## Use Case Description — UC-37 Withdraw Application

| Use Case ID | Use Case Name | Description | Actors | Preconditions | Postconditions | Main Flow |
|---|---|---|---|---|---|---|
| **UC-37** | Withdraw Application | A student withdraws an eligible application. The system enforces ownership and withdrawal rules, records the status transition, and notifies the employer. [FR-31] | Student; Employer (receives an in-app notification) | Student is signed in. The application belongs to the student, has status `submitted`, `under_review`, or `shortlisted`, and has no scheduled interview when processed. | **Success:** status becomes `withdrawn`; status history and employer notification are saved; the application and attached CV reference remain. **Failure:** no partial status, history, or notification changes are persisted. | 1. The student opens application details, selects **Withdraw application**, and confirms.<br>2. The system validates the POST request, verifies the student role, and resolves the student's profile.<br>3. The system locks the application and verifies both profile ownership and signed-in user identity.<br>4. The system checks the status and confirms no interview is scheduled.<br>5. The system updates the status, records history, and creates the employer notification in one transaction.<br>6. The system commits and displays a success confirmation.<br>**Alternative flows:** Missing or non-owned application: return `404`. Non-withdrawable status or scheduled interview: roll back and show an explanation. Persistence failure: roll back and report no success. |

## Transaction and Concurrency Behavior

- The application row is locked before checking eligibility. The application ID, student profile ID, and signed-in user ID must all match.
- Interview scheduling, rescheduling, and cancellation also lock the associated application row. This serializes those mutations with withdrawal, preventing an interview from being scheduled concurrently after the withdrawal check.
- A scheduled interview, terminal application status, ownership failure, or database error prevents a partial update. The status, history, and notification either commit together or roll back together.
- The employer receives an in-app notification; this flow does not send email.
