# SRS v2 — Menna contribution draft

> Working notes only, not a submission-ready section. Rewrite in your own words,
> confirm the open decisions with the team, and format the final use-case
> description using the course's IEEE template.

## Scope and traceability

- **New requirement:** FR-31 — Withdraw Application
- **Owner:** Menna
- **SRS sections:** 3.1 Functional Requirements; 3.2.2 Use Case Descriptions
- **Related existing behavior:** FR-19 application submission; FR-20 application
  history and timeline; FR-22 application status updates.
- **Proposed use case ID:** UC-31

## FR-31 drafting notes

Use these points to write the requirement in the team's SRS style:

- The actor is an authenticated student.
- A student may request withdrawal only for an application belonging to that
  student's profile.
- A successful withdrawal changes the application's status to `withdrawn` and
  adds a corresponding status-history entry.
- The status change and history entry must be persisted atomically.
- A request for another student's application must not disclose or modify that
  application.
- Repeated withdrawal requests and requests for applications in non-withdrawable
  states must leave the record unchanged and show an appropriate response.
- **Proposed withdrawable states:** `submitted`, `under_review`, `shortlisted`.
- **Proposed non-withdrawable states:** `accepted`, `rejected`, `withdrawn`.
- **Confirmed behavior:** withdrawal is blocked while an interview is scheduled;
  the employer receives an in-app notification after a successful withdrawal.
- **Route:** `POST /student/applications/<application_id>/withdraw`. A missing
  application or one not owned by the student returns not found; a state or
  scheduled-interview conflict is shown on the application detail page.
- Preserve the existing application and its CV reference; withdrawal should not
  delete the application or its history.

## UC-31 — IEEE use-case description working outline

Fill in and rewrite these fields to match the lecture-slide template and final
implementation.

| Field | Draft notes to complete |
|---|---|
| Use case name | Withdraw Application |
| Use case ID | UC-31 |
| Primary actor | Student |
| Supporting actors | Employer (receives an in-app notification) |
| Goal | Record the student's decision to withdraw an eligible application. |
| Preconditions | Student is authenticated; the application exists and belongs to the student's profile; its status is withdrawable; no interview is scheduled. |
| Trigger | Student chooses the withdrawal action from an application page and confirms it. |
| Main success flow | 1. Student requests withdrawal. 2. System checks authentication, ownership, status, and scheduled interviews. 3. System records `withdrawn`, appends the status-history entry, and notifies the employer in one transaction. 4. System confirms the result. |
| Alternative flows | Application is missing/not owned; status is not withdrawable; an interview is scheduled; persistence fails. The application remains unchanged and the student sees an appropriate response. |
| Postconditions | Success: status and history are both saved. Failure: neither is changed. |
| Special requirements | Student-role authorization, CSRF protection for the POST request, and transaction consistency. |

## Acceptance scenarios to map to tests

1. Owner withdraws an eligible application: status becomes `withdrawn` and one
   history entry is added.
2. A different student cannot withdraw the application; no data changes.
3. An accepted, rejected, or already withdrawn application cannot be withdrawn
   again; no additional history entry is added.
4. If persistence fails, status and history remain consistent.
