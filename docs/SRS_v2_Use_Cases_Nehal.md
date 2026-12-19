# SRS v2 Additions — Use Case Diagrams & Descriptions (Nehal Sallam)

**Project:** Internship & Career Portal (ICP) — CSAI 203, Team 05  
**Author:** Nehal Sallam (`202401945`)  
**Baseline:** Extends SRS v1 (`docs/CSAI203_SRS_Team05_202400939 (1).pdf`, Figures 1–3 and `UC-01`–`UC-31`) following the same IEEE Use Case Description template and UML diagram notation.

---

## 3.1 Functional Requirements (v2 Addition)

| ID | Requirement | Actor | Detailed description and scenarios |
|---|---|---|---|
| **FR-33** | **Recommended Opportunities** | Student | A signed-in student opens the **Recommended** page (`/student/recommendations`) to view open, published opportunities ranked by relevance to their profile (`skills`, `interests`, and `program`). The system uses a selectable recommendation strategy (**Skill match** or **Skills & interests**), excludes closed, expired, or already-applied listings, shows a match percentage and matched skills/topics for each result, and lets the student view, save, or apply directly. **Alternative:** if the student has not filled in skills, interests, or program yet, the system shows an empty-state prompt linking to their profile; if no open opportunities match, it invites them to switch strategies or browse all opportunities. |

---

## 3.2.1 Use Case Diagrams (v2 Additions)

In SRS v1, three high-level diagrams covered the whole system (`UC-01`–`UC-31`). In SRS v2, the following two focused Use Case Diagrams expand the discovery/recommendation and employer applicant-review workflows. Yellow ellipses denote system use cases, blue ellipses denote user-facing use cases, and multiplicities (`1`, `0..*`) show actor participation.

### Figure 4 — Opportunity Discovery, Saved Opportunities & Personalized Recommendations

![Figure 4: Opportunity Discovery, Saved Opportunities and Personalized Recommendations](diagrams/uc_diagram_4_discovery_recommendations.svg)

*Caption:* Figure 4 expands Guest and Student discovery (`UC-04`–`UC-07`) and introduces personalized recommendations (`UC-32`–`UC-34`, FR-33). `Student` generalizes `Guest` and inherits public search, filtering, and opportunity details.

```mermaid
flowchart LR
  Guest((Guest)) --> UC04([Search Opportunities])
  Guest --> UC06([View Opportunity Details])
  UC05([Filter and Sort Results]) -.->|extend| UC04
  Student((Student)) -->|generalization| Guest
  Student --> Save([Save Opportunity])
  Student --> UC07([Manage Saved Opportunities])
  Student --> UC32([View Recommended Opportunities])
  Save -.->|include| Validate([Validate Listing Availability])
  UC32 -.->|include| UC34([Score & Rank Opportunities])
  UC33([Select Recommendation Strategy]) -.->|extend| UC32
```

### Figure 5 — Employer Applicant Review & Selection Workflow

![Figure 5: Employer Applicant Review and Selection Workflow](diagrams/uc_diagram_5_applicant_review_selection.svg)

*Caption:* Figure 5 details the employer-side applicant review and selection flow (`UC-20`–`UC-24` plus `UC-35` and `UC-36`), highlighting ownership verification before reading applicant details or downloading CVs, status history auditing, and applicant notifications.

```mermaid
flowchart LR
  Employer((Employer)) --> UC20([View Listing Applicants])
  Employer --> Inspect([Inspect Applicant Profile & CV])
  Employer --> UC35([Download Applicant CV])
  Employer --> UC21([Update Application Status])
  Employer --> UC22([Schedule Interview])
  FilterSort([Filter & Sort Applicants]) -.->|extend| UC20
  Inspect -.->|include| UC36([Verify Employer Ownership])
  UC35 -.->|extend| Inspect
  UC35 -.->|include| UC36
  UC21 -.->|include| RecordHist([Record Status History])
  UC21 -.->|include| UC24([Notify Applicant])
  UC22 -.->|include| UC24
  UC23([Reschedule or Cancel Interview]) -.->|extend| UC22
```

---

## 3.2.2 Use Case Descriptions (IEEE Template — v2 Additions)

These use cases supplement `UC-01`–`UC-31` in SRS v1. Existing use cases shown in Figures 4 and 5 (`UC-04`, `UC-05`, `UC-06`, `UC-07`, `UC-20`, `UC-21`, `UC-22`, `UC-23`, `UC-24`) retain their definitions in SRS v1 Section 3.2.2.

| Use Case ID | Use Case Name | Description | Actors | Preconditions | Postconditions | Main Flow |
|---|---|---|---|---|---|---|
| **UC-32** | View Recommended Opportunities | A signed-in student views open published opportunities ranked for their profile. Includes `UC-34`. [FR-33] | Student | Student is signed in and has a profile. | Ranked open recommendations (with match scores and matched skills) are displayed. | 1. Open the Recommended page.<br>2. The system loads the student's profile, open published opportunities, applied IDs, and saved map.<br>3. The system scores and ranks opportunities (`UC-34`).<br>4. The student sees ranked listings and may View, Save, or Apply.<br>**Alternative flow:** Empty profile skills/interests/program: show prompt to update profile. No matches (`score = 0`): show empty state with Browse and Update Profile links. |
| **UC-33** | Select Recommendation Strategy | A student switches the matching strategy used to rank recommendations. Extends `UC-32`. [FR-33] | Student | Student is on the Recommended page (`UC-32`). | Recommendations are re-ranked using the chosen strategy (`Skill match` or `Skills & interests`). | 1. Select a matching mode (**Skill match** or **Skills & interests**).<br>2. The system instantiates the selected strategy in `OpportunityRecommender`.<br>3. The system re-scores and displays the updated list.<br>**Alternative flow:** Unrecognized strategy query parameter: fall back to the default **Skill match** strategy. |
| **UC-34** | Score & Rank Opportunities | The system filters out closed, expired, and already-applied listings and ranks remaining listings using the active strategy. [FR-33] | System | Student profile and open listings are loaded (included in `UC-32`). | Scored items (`score > 0`) are ordered by highest score, then earliest deadline. | 1. Exclude non-open or already-applied opportunities.<br>2. Execute `strategy.score(profile, item)` on each candidate.<br>3. Keep items with `score > 0`.<br>4. Sort descending by score (and ascending by deadline) and return up to 10 results.<br>**Alternative flow:** Zero candidates score above 0: return an empty list. |
| **UC-35** | Download Applicant CV | An employer downloads the PDF CV attached to an application for their listing. Extends `UC-20` / Inspect Applicant; includes `UC-36`. [FR-21, NFR-05] | Employer | Employer is signed in and viewing an application with an attached CV. | The PDF file is served to the authorized employer. | 1. Select **View / Download PDF** on an applicant detail page.<br>2. The system verifies employer ownership (`UC-36`).<br>3. The system retrieves and streams the stored PDF file.<br>**Alternative flow:** Missing CV or unauthorized employer: deny access (`403`/`404`) and return no file. |
| **UC-36** | Verify Employer Ownership | The system confirms that the signed-in employer owns the opportunity associated with the applicant or CV request. [FR-21, NFR-02, NFR-05] | System | Employer requested an applicant list, applicant detail, or CV download. | Access is permitted for the owner, or denied with `404`/`403` for any other user. | 1. Load the signed-in employer's profile.<br>2. Check that the target opportunity's `employer_profile_id` matches the employer's profile.<br>3. Allow access to proceed.<br>**Alternative flow:** Non-owner or missing listing: abort with `404` (or `403` for non-employer/unauthorized CV download). |
