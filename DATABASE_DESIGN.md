# PATHMATE 2.0 — Database Design Specification

## 1. Design Principles
- **Normalized Relational Core:** Clean separation between users, profiles, questionnaire submissions, sectors, careers, colleges, scholarships, saved bookmarks, OTP verification records, and Orbit AI chat logs.
- **SQLite Today, PostgreSQL Tomorrow:**
  - Uses standard SQLAlchemy types (`Integer`, `String`, `Text`, `Float`, `Boolean`, `DateTime(timezone=True)`, `JSON`).
  - Avoids vendor-specific SQL dialects or raw SQLite-only pragma queries in business logic.
  - Enables Alembic `render_as_batch=True` so SQLite schema migrations work smoothly alongside PostgreSQL migrations.
- **Referential Integrity & Cascading:** Foreign keys have explicit `ondelete="CASCADE"` for user-owned records and explicit constraint naming conventions for clean Alembic diffs.
- **Data Transparency & Provenance:** Every guidance entity (`Sector`, `Career`, `College`, `Scholarship`) carries `source`, `verification_status`, and `last_verified_at`.
- **Privacy & Security:** Passwords and OTPs are stored strictly as cryptographic hashes (`password_hash`, `otp_hash`), never plaintext.

---

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    User ||--|| UserProfile : has
    User ||--o{ InterestQuestionnaire : submits
    User ||--o{ SavedCareer : bookmarks
    User ||--o{ SavedCollege : bookmarks
    User ||--o{ SavedScholarship : bookmarks
    User ||--o{ OrbitConversation : owns

    Sector ||--o{ Career : contains
    Career ||--o{ SavedCareer : saved_by
    College ||--o{ SavedCollege : saved_by
    Scholarship ||--o{ SavedScholarship : saved_by
    OrbitConversation ||--o{ OrbitMessage : contains
```

---

## 3. Table Definitions

### 3.1 `users`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `Integer` | `PK` | Auto-increment ID |
| `username` | `String(64)` | `NOT NULL`, `INDEX` | Display username (first letter used for avatar) |
| `email` | `String(255)` | `NOT NULL`, `UNIQUE`, `INDEX` | Lowercased canonical verified email |
| `password_hash` | `String(255)` | `NOT NULL` | Werkzeug secure hash (`scrypt` / `pbkdf2:sha256`) |
| `is_verified` | `Boolean` | `NOT NULL`, default `True` | Verified via OTP at registration |
| `created_at` | `DateTime(tz)` | `NOT NULL` | UTC timestamp |
| `updated_at` | `DateTime(tz)` | `NOT NULL` | Auto-updated UTC timestamp |

### 3.2 `user_profiles`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `Integer` | `PK` | |
| `user_id` | `Integer` | `FK(users.id, CASCADE)`, `UNIQUE`, `NOT NULL` | 1-to-1 with `users` |
| `education_level` | `String(100)` | Nullable | e.g., Class 10, Class 12, Diploma, Undergraduate |
| `current_course` | `String(150)` | Nullable | e.g., Computer Science, MPC, B.Tech CSE |
| `state` | `String(100)` | Nullable | Preferred or home state |
| `city` | `String(100)` | Nullable | Preferred or home city |
| `interests_json` | `JSON` | `NOT NULL`, default `[]` | Selected interest tags / sector slugs |
| `bio` | `Text` | Nullable | Short student goal / summary |
| `updated_at` | `DateTime(tz)` | `NOT NULL` | |

### 3.3 `otp_verifications`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `Integer` | `PK` | |
| `email` | `String(255)` | `NOT NULL`, `INDEX` | Target email (lowercased) |
| `purpose` | `String(32)` | `NOT NULL`, default `"register"` | `"register"` or `"email_change"` |
| `user_id` | `Integer` | `FK(users.id, CASCADE)`, Nullable | Set for `"email_change"` |
| `otp_hash` | `String(255)` | `NOT NULL` | Hash of 6-digit OTP |
| `expires_at` | `DateTime(tz)` | `NOT NULL` | UTC expiry (10 mins) |
| `resend_available_at` | `DateTime(tz)` | `NOT NULL` | Enforces 60s resend cooldown |
| `attempts` | `Integer` | `NOT NULL`, default `0` | Max 5 failed verification attempts |
| `verified` | `Boolean` | `NOT NULL`, default `False` | Marks consumed OTP |
| `created_at` | `DateTime(tz)` | `NOT NULL` | |

### 3.4 `interest_questionnaires`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `Integer` | `PK` | |
| `user_id` | `Integer` | `FK(users.id, CASCADE)`, `NOT NULL`, `INDEX` | |
| `responses_json` | `JSON` | `NOT NULL` | Structured answers (education, subjects, interests, work hours, stress, environment, salary preference) |
| `results_json` | `JSON` | `NOT NULL` | Ranked sector scores + explainable match reasons |
| `created_at` | `DateTime(tz)` | `NOT NULL` | |
| `updated_at` | `DateTime(tz)` | `NOT NULL` | |

### 3.5 `sectors`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `Integer` | `PK` | |
| `name` | `String(150)` | `NOT NULL`, `UNIQUE` | e.g., `Computer Science & IT` |
| `slug` | `String(150)` | `NOT NULL`, `UNIQUE`, `INDEX` | e.g., `computer-science-it` |
| `icon` | `String(64)` | `NOT NULL` | Icon key in `app/icons.py` |
| `short_description` | `String(320)` | `NOT NULL` | Card summary |
| `description` | `Text` | `NOT NULL` | Detailed overview |
| `future_opportunities` | `Text` | `NOT NULL` | Growth outlook summary |
| `skills_overview_json` | `JSON` | `NOT NULL` | Core sector skills list |
| `matching_profile_json` | `JSON` | `NOT NULL` | Deterministic weights (subjects, interests, work hours, stress, environment, salary tiers) |
| `future_demand_rating` | `Float` | `NOT NULL` | 1.0–5.0 PATHMATE estimate |
| `automation_exposure_rating` | `Float` | `NOT NULL` | 1.0–5.0 PATHMATE estimate (higher = higher exposure) |
| `opportunities_rating` | `Float` | `NOT NULL` | 1.0–5.0 PATHMATE estimate |
| `stability_rating` | `Float` | `NOT NULL` | 1.0–5.0 PATHMATE estimate |
| `overall_rating` | `Float` | `NOT NULL` | Weighted PATHMATE assessment (1.0–5.0) |
| `source` | `String(255)` | `NOT NULL` | Provenance note |
| `verification_status` | `String(64)` | `NOT NULL` | e.g., `pathmate_estimate` |
| `last_verified_at` | `String(32)` | `NOT NULL` | ISO date `YYYY-MM-DD` |

### 3.6 `careers`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `Integer` | `PK` | |
| `sector_id` | `Integer` | `FK(sectors.id, CASCADE)`, `NOT NULL`, `INDEX` | Parent sector |
| `title` | `String(150)` | `NOT NULL`, `INDEX` | Career title |
| `slug` | `String(150)` | `NOT NULL`, `UNIQUE`, `INDEX` | URL/anchor slug |
| `is_featured` | `Boolean` | `NOT NULL`, default `False` | Surfaced in Dashboard Explore |
| `description` | `Text` | `NOT NULL` | Role overview |
| `entry_salary_min` | `Integer` | `NOT NULL` | Estimated INR/year (entry) |
| `entry_salary_max` | `Integer` | `NOT NULL` | Estimated INR/year (entry) |
| `mid_salary_min` | `Integer` | `NOT NULL` | Estimated INR/year (mid-career) |
| `mid_salary_max` | `Integer` | `NOT NULL` | Estimated INR/year (mid-career) |
| `education_requirements` | `Text` | `NOT NULL` | Degrees/diplomas |
| `skills_json` | `JSON` | `NOT NULL` | `["Python", ...]` |
| `certifications_json` | `JSON` | `NOT NULL` | Recommended certs |
| `roadmap_json` | `JSON` | `NOT NULL` | Step-by-step career progression |
| `stress_level` | `String(32)` | `NOT NULL` | `Low` / `Moderate` / `High` (estimate) |
| `work_timings` | `String(120)` | `NOT NULL` | Estimated typical hours |
| `work_environment` | `String(120)` | `NOT NULL` | Office / Remote / Hospital / Field / Lab |
| `future_demand_rating` | `Float` | `NOT NULL` | 1.0–5.0 estimate |
| `automation_exposure_rating` | `Float` | `NOT NULL` | 1.0–5.0 estimate |
| `overall_rating` | `Float` | `NOT NULL` | 1.0–5.0 PATHMATE estimate |
| `source` | `String(255)` | `NOT NULL` | |
| `verification_status` | `String(64)` | `NOT NULL` | e.g., `pathmate_estimate` |
| `last_verified_at` | `String(32)` | `NOT NULL` | ISO date `YYYY-MM-DD` |

### 3.7 `colleges`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `Integer` | `PK` | |
| `name` | `String(200)` | `NOT NULL`, `INDEX` | Institution name |
| `slug` | `String(200)` | `NOT NULL`, `UNIQUE`, `INDEX` | |
| `state` | `String(100)` | `NOT NULL`, `INDEX` | Indian state / UT |
| `city` | `String(100)` | `NOT NULL`, `INDEX` | City |
| `location` | `String(220)` | `NOT NULL` | Formatted `"City, State"` |
| `courses_json` | `JSON` | `NOT NULL` | Offered degree/diploma courses |
| `career_paths_json` | `JSON` | `NOT NULL` | Relevant career slugs / sector slugs |
| `annual_fee_min` | `Integer` | `NOT NULL` | Approximate INR/year |
| `annual_fee_max` | `Integer` | `NOT NULL` | Approximate INR/year |
| `college_type` | `String(64)` | `NOT NULL`, `INDEX` | `Government`, `Private`, `Deemed`, `Autonomous` |
| `admission_requirements` | `Text` | `NOT NULL` | Entrance exams / eligibility |
| `description` | `Text` | `NOT NULL` | Overview |
| `rating` | `Float` | `NOT NULL` | PATHMATE assessment rating (1.0–5.0) |
| `official_website` | `String(255)` | `NOT NULL` | Institutional portal URL |
| `source` | `String(255)` | `NOT NULL` | Data provenance |
| `verification_status` | `String(64)` | `NOT NULL` | `institutional_reference` or `sample_development` |
| `last_verified_at` | `String(32)` | `NOT NULL` | ISO date |

### 3.8 `scholarships`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `Integer` | `PK` | |
| `name` | `String(220)` | `NOT NULL`, `UNIQUE` | Scheme name |
| `slug` | `String(220)` | `NOT NULL`, `UNIQUE`, `INDEX` | |
| `provider` | `String(180)` | `NOT NULL` | Ministry / Agency / Foundation |
| `description` | `Text` | `NOT NULL` | Summary of benefits & scope |
| `education_levels_json` | `JSON` | `NOT NULL` | Eligible levels |
| `courses_json` | `JSON` | `NOT NULL` | Eligible courses/streams |
| `eligibility_json` | `JSON` | `NOT NULL` | Structured criteria (`min_percentage`, `categories`, `gender`, `disability_required`, `college_types`, `assistance_types`, `states`) |
| `family_income_limit` | `Integer` | Nullable | Max annual family income in INR (null if not income-capped) |
| `award_amount_min` | `Integer` | Nullable | INR/year (nullable if variable) |
| `award_amount_max` | `Integer` | Nullable | INR/year |
| `award_summary` | `String(255)` | `NOT NULL` | Human-readable award note |
| `required_documents_json` | `JSON` | `NOT NULL` | Document checklist |
| `deadline` | `String(120)` | `NOT NULL` | Exact verified date or `"Check official portal (annual cycle)"` |
| `official_application_url` | `String(255)` | `NOT NULL` | Official portal URL (e.g., `https://scholarships.gov.in/`) |
| `source` | `String(255)` | `NOT NULL` | Portal/scheme reference |
| `verification_status` | `String(64)` | `NOT NULL` | `portal_reference` or `sample_development` |
| `last_verified_at` | `String(32)` | `NOT NULL` | ISO date |

### 3.9 Saved Bookmarks (`saved_careers`, `saved_colleges`, `saved_scholarships`)
- `saved_careers`: `(id, user_id FK CASCADE, career_id FK CASCADE, created_at)` with `UNIQUE(user_id, career_id)`.
- `saved_colleges`: `(id, user_id FK CASCADE, college_id FK CASCADE, created_at)` with `UNIQUE(user_id, college_id)`.
- `saved_scholarships`: `(id, user_id FK CASCADE, scholarship_id FK CASCADE, created_at)` with `UNIQUE(user_id, scholarship_id)`.

### 3.10 Orbit AI (`orbit_conversations`, `orbit_messages`)
- `orbit_conversations`: `(id, user_id FK CASCADE INDEX, title String(160), created_at, updated_at)`.
- `orbit_messages`: `(id, conversation_id FK CASCADE INDEX, role String(16) ['user'|'assistant'], content Text, created_at)`.
