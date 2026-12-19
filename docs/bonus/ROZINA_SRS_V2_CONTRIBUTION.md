# SRS v2 Additions — Change Password and Moderation History (Rozina)

**Project:** Internship & Career Portal (ICP) — CSAI 203, Team 05

**Author:** Rozina Ahmed
**Baseline:** Extends SRS v1 (`UC-01`–`UC-31`), Nehal's SRS v2 additions (`UC-32`–`UC-36`) and Menna's (`UC-37`). Same functional-requirement and IEEE use-case-description format.

---

## 3.1 Functional Requirements (v2 Addition)

| ID | Requirement | Actor | Detailed description and scenarios |
|---|---|---|---|
| **FR-30** | **Change Password** | Student, Employer, Administrator | A signed-in user opens **Password** from the navigation bar, enters the current password, a new password and the new password again. The system checks that the current password is correct, that the new password meets the registration strength rules (8–64 characters, upper and lowercase letters, a digit and a symbol, not a common password, not containing the user's name or email), that it differs from the current password, and that both new entries match. On success the new password is stored as a salted hash, the session is renewed so the user stays signed in on this device, and a confirmation is shown; the old password no longer works. **Alternative flows:** a wrong or missing current password, a weak or reused new password, or a confirmation that does not match shows a field-level error and changes nothing; password values are never shown back on the page; a guest is sent to the login page. |
| **FR-34** | **View Moderation History** | Administrator | An administrator opens **History** to see every moderation decision in one list, newest first: employer approvals and rejections (FR-08), hidden listings and dismissed reports (FR-28) and account suspensions and reactivations (FR-29). Each row shows the date and time, the action, the affected account or listing (with the report number when there is one), the administrator who acted and the note. The administrator can filter by action type, administrator, date range (from / to) and a search text that matches the target's name or email, the listing title or the note; results are shown 20 per page. **Alternative flows:** an unknown action type, an invalid administrator, an invalid or future date, or an end date before the start date shows an error next to that filter and the list is shown without that filter; no matching action shows an empty state; students, employers and guests cannot open the page (403, or the login page for guests). The history is read-only. |

---

## 3.2.1 Use Case Diagram (v2 Addition)

```mermaid
flowchart LR
  User((Student / Employer / Administrator)) --> UC38([UC-38 Change Password])
  UC38 -.->|include| Verify([Verify current password])
  UC38 -.->|include| Strength([Check new password rules])
  Admin((Administrator)) --> UC39([UC-39 View Moderation History])
  UC39 -.->|extend| Filter([Filter history])
  UC39 -.->|include| Log([Read moderation audit log])
```

*Caption:* Every signed-in role can change its own password (`UC-38`), which always verifies the current password and checks the new password rules. Only the Administrator views the moderation history (`UC-39`), which reads the audit log written by the decisions of FR-08, FR-28 and FR-29 and can optionally be filtered.

---

## 3.2.2 Use Case Descriptions (IEEE Template — v2 Addition)

| Use Case ID | Use Case Name | Description | Actors | Preconditions | Postconditions | Main Flow |
|---|---|---|---|---|---|---|
| **UC-38** | Change Password | A signed-in user replaces their password after proving they know the current one. [FR-30] | Student, Employer, Administrator | User is signed in and the account is active. | **Success:** the new password hash is stored, the old password stops working and the user stays signed in with a renewed session. **Failure:** the stored password is unchanged. | 1. The user selects **Password** in the navigation bar.<br>2. The system shows the form with current password, new password (with the strength checklist) and confirm password.<br>3. The user fills in the three fields and submits.<br>4. The system checks the CSRF token and that the current password is correct.<br>5. The system checks the new password rules and that it differs from the current one and matches the confirmation.<br>6. The system stores the new password as a salted hash.<br>7. The system renews the session and shows "Your password was changed."<br>**Alternative flows:** At step 4, a wrong or missing current password shows "Your current password is incorrect." At step 5, a weak, reused or mismatched new password shows the reason under that field. In both cases nothing is saved and no password is shown back. A guest opening the page is sent to the login page. |
| **UC-39** | View Moderation History | An administrator reviews all past moderation decisions and can narrow them with filters. [FR-34] | Administrator | Administrator is signed in. | The requested page of matching moderation actions is shown; no data is changed. | 1. The administrator selects **History** in the navigation bar.<br>2. The system loads the moderation actions, newest first, 20 per page, with the total count.<br>3. The system shows date, action, target, administrator and note for each action.<br>4. Optionally the administrator chooses an action type, an administrator, a date range or a search text and selects **Apply filters**.<br>5. The system validates the filters and shows only matching actions.<br>6. The administrator moves between pages with **Previous** / **Next**; the filters are kept.<br>**Alternative flows:** At step 5, an invalid filter value shows an error next to that filter and is ignored. If nothing matches, an empty state is shown. A student or employer receives 403; a guest is sent to the login page. |

---

## Tests (at least one unit test per FR)

- **FR-30:** `tests/test_change_password.py` (18 tests: every rule, success path, old password refused afterwards, nothing echoed back, every role can open the page, guests redirected) and `tests/test_test_database.py::test_change_password_on_real_mysql`.
- **FR-34:** `tests/test_moderation_history.py` (20 tests: filter validation, safe paging, parameterized SQL, admin-only access, all six action types shown, filtering and paging, empty state) and `tests/test_test_database.py::test_moderation_history_on_real_mysql`.
