# Design v2 — Menna contribution draft

> Working scaffold for Menna's additional sequence diagram only. The team must
> align component names and behavior with the implemented bonus architecture,
> then redraw/format the figure for the final Design v2 document. This file is
> not the complete Design v2 deliverable.

## Figure draft — Withdraw an application (FR-31)

The sequence reflects the implemented withdrawal flow. Controllers call
repositories, and repositories share the request's database connection so the
status update, history entry, and employer notification are atomic.

```plantuml
@startuml
actor Student
participant "Application Blueprint" as Blueprint
participant "Withdraw Controller" as Controller
participant "Role / CSRF Checks" as Auth
participant "ApplicationRepository" as Repository
database "MySQL" as DB

Student -> Blueprint: POST withdraw(application_id)
Blueprint -> Auth: verify student session
Auth --> Blueprint: authenticated student identity
Blueprint -> Repository: withdraw(application_id, student_profile_id, user_id)
Repository -> DB: begin transaction
Repository -> DB: select owned application for update
DB --> Repository: application and current status

alt application missing or not owned
    Repository -> DB: rollback
    Repository --> Blueprint: not found
    Blueprint --> Student: show not-found response
else status is not withdrawable
    Repository -> DB: rollback
    Repository --> Blueprint: withdrawal not allowed
    Blueprint --> Student: show conflict / validation response
else scheduled interview exists
    Repository -> DB: rollback
    Repository --> Blueprint: interview conflict
    Blueprint --> Student: show conflict response
else eligible application
    Repository -> DB: update status to withdrawn
    Repository -> DB: insert status-history row
    Repository -> DB: insert employer notification
    Repository -> DB: commit
    Repository --> Blueprint: success
    Blueprint --> Student: show confirmation
end
@enduml
```

## Notes before combining into Design v2

- The application POST is protected by the app's global CSRF check.
- Use the course's required sequence-diagram description template when adding
  the figure to Design v2.
