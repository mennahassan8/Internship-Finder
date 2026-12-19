# SRS v2 Additions — Application Withdrawal (Menna)

**Project:** Internship & Career Portal (ICP) — CSAI 203, Team 05

**Author:** Menna
**Baseline:** Extends SRS v1 (`../CSAI203_SRS_Team05_202400939 (1).pdf`, Figures 1–3 and `UC-01`–`UC-31`) and the SRS v2 additions in `../SRS_v2_Use_Cases_Nehal.md` (`UC-32`–`UC-36`). This section follows the same functional-requirement and IEEE use-case-description format.

---

## 3.1 Functional Requirements (v2 Addition)

| ID | Requirement | Actor | Detailed description and scenarios |
|---|---|---|---|
| **FR-31** | **Withdraw Application** | Student | An authenticated student may withdraw an application belonging to their profile while its status is `submitted`, `under_review`, or `shortlisted`, provided that no interview is currently scheduled for the application. The system changes the status to `withdrawn`, records the status transition in application history, and creates an in-app notification for the employer. The application, its history, and its attached CV reference are retained. The status change, history entry, and notification are committed in one database transaction. **Alternative flows:** a missing or non-owned application returns not found without revealing its details; a terminal status (`accepted`, `rejected`, or `withdrawn`) or scheduled interview prevents withdrawal and leaves the application unchanged; a persistence failure rolls back the transaction. |

---

## 3.2.1 Use Case Diagrams (v2 Addition)

SRS v1 defines `UC-01`–`UC-31`; the existing SRS v2 addition defines `UC-32`–`UC-36`. Figure 6 adds the student withdrawal flow and its included ownership/eligibility check, history recording, and employer notification.

### Figure 6 — Student Application Withdrawal

![Figure 6: Student Application Withdrawal](../diagrams/uc_diagram_6_application_withdrawal.svg)

*Caption:* Figure 6 shows the Student initiating `UC-37`. The system verifies that the application belongs to the student and can be withdrawn, records the status-history entry, and notifies the Employer after a successful withdrawal. An application with a scheduled interview is not eligible.

```mermaid
flowchart LR
  Student((Student)) --> UC37([UC-37 Withdraw Application])
  UC37 -.->|include| Check([Verify ownership and withdrawal eligibility])
  UC37 -.->|include| History([Record withdrawal in status history])
  UC37 -.->|include| Notify([Create employer notification])
  Employer((Employer)) --- Notify
```

---

## 3.2.2 Use Case Descriptions (IEEE Template — v2 Addition)

This use case supplements `UC-01`–`UC-36`. The existing use cases retain their definitions in SRS v1 and the SRS v2 additions.

| Use Case ID | Use Case Name | Description | Actors | Preconditions | Postconditions | Main Flow |
|---|---|---|---|---|---|---|
| **UC-37** | Withdraw Application | A student withdraws an eligible application. The system enforces ownership and withdrawal rules, records the resulting status transition, and notifies the employer. [FR-31] | Student; Employer (receives an in-app notification) | Student is signed in. The application must belong to the student, be in a withdrawable status, and have no scheduled interview when the request is processed. | **Success:** application status is `withdrawn`; a status-history entry and employer notification are saved; the application and attached CV reference remain. **Failure:** no partial status, history, or notification changes are persisted. | 1. The student opens their application details, selects **Withdraw application**, and confirms the action.<br>2. The system validates the POST request, verifies the student role, and resolves the student's profile.<br>3. The system loads and locks the application, verifying both application ownership and the signed-in user's identity.<br>4. The system confirms the status is `submitted`, `under_review`, or `shortlisted`, and checks that no interview has status `scheduled`.<br>5. The system changes the status to `withdrawn`, adds the status-history entry, and creates an in-app notification for the employer using the same transaction.<br>6. The system commits and displays a success confirmation.<br>**Alternative flows:** At step 3, a missing or non-owned application returns `404`. At step 4, an ineligible status or scheduled interview rolls back and displays an explanation. If persistence fails at step 5, the transaction is rolled back and no success is reported. |
