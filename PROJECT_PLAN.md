# PATHMATE 2.0 — Master Implementation & Architecture Plan

**Tagline:** *"Not all paths are written. Some are discovered."*  
**Brand:** PATHMATE | **AI Assistant:** Orbit AI | **Support:** `pathmate.help@gmail.com`

---

## 1. Executive Summary & Architecture Overview

PATHMATE 2.0 is a full-stack, database-driven career discovery and educational guidance web application built with **Python (Flask)**, **SQLAlchemy ORM**, **Flask-Migrate**, **Flask-Login**, **Flask-WTF (CSRF)**, and **SQLite** (designed for seamless migration to **PostgreSQL**).

### Architectural Pattern
- **Application Factory Pattern** (`app/__init__.py` via `create_app(config_name)`).
- **Thin Routes / Fat Services**: Blueprints (`app/routes/*.py`) handle HTTP request parsing, authentication/authorization checks, CSRF validation, and template/JSON responses. Business logic lives exclusively in `app/services/*.py`.
- **Normalized Relational Schema + JSON Metadata**: Core entities (`User`, `UserProfile`, `Sector`, `Career`, `College`, `Scholarship`, `Saved*`, `OTPVerification`, `InterestQuestionnaire`, `OrbitConversation`, `OrbitMessage`) use strict foreign keys, unique constraints, and indexes, with structured JSON columns for multi-valued arrays (skills, certifications, roadmaps, courses, eligibility rules) compatible with both SQLite and PostgreSQL `JSON`/`JSONB`.
- **Server-Rendered Jinja2 + Progressive Enhancement JS**: Clean HTML5/CSS3/Vanilla JS + Lucide SVG icons, CSS custom properties for dark-first theming (`dark` default, `light` toggle persisted via `localStorage` + `data-theme` attribute before first paint to prevent FOUC), and modular client JS per domain.

---

## 2. Folder Structure

```text
PATHMATE/
├── run.py                          # WSGI / CLI entrypoint
├── requirements.txt                # Pinned Python dependencies
├── .env.example                    # Environment variable template (never commit .env)
├── .gitignore                      # Excludes .env, instance/, __pycache__, venv/, etc.
├── README.md                       # Setup, architecture, Fedora/Linux run guide
├── PROJECT_PLAN.md                 # This master plan & Swarm boundary specification
├── DATABASE_DESIGN.md              # Detailed relational schema & ER design
├── PROGRESS.md                     # Phase-by-phase completion log
│
├── app/
│   ├── __init__.py                 # Application factory, blueprints, error handlers, security headers
│   ├── config.py                   # Base, Development, Testing, Production configs
│   ├── extensions.py               # db, migrate, login_manager, csrf, limiter instances
│   ├── icons.py                    # Consistent inline Lucide-compatible SVG icon helper for Jinja2
│   │
│   ├── models/
│   │   ├── __init__.py             # Exports all ORM models for Alembic discovery
│   │   ├── user.py                 # User, UserProfile, OTPVerification, InterestQuestionnaire
│   │   ├── sector.py               # Sector
│   │   ├── career.py               # Career
│   │   ├── college.py              # College
│   │   ├── scholarship.py          # Scholarship
│   │   ├── saved_items.py          # SavedCareer, SavedCollege, SavedScholarship
│   │   └── orbit.py                # OrbitConversation, OrbitMessage
│   │
│   ├── routes/
│   │   ├── __init__.py             # Blueprint registration helper
│   │   ├── main.py                 # / (index), /health
│   │   ├── auth.py                 # /login, /register, /logout, /api/auth/send-otp
│   │   ├── dashboard.py            # /dashboard
│   │   ├── profile.py              # /profile, profile updates, password change, email-change OTP, saved items removal
│   │   ├── interests.py            # /interests, POST evaluation & persistence
│   │   ├── explore.py              # /explore, /sectors/<slug>, career save toggle API
│   │   ├── colleges.py             # /colleges, deterministic search/filter API, college save toggle API
│   │   ├── scholarships.py         # /scholarships, deterministic matching API, scholarship save toggle API
│   │   ├── orbit_ai.py             # /orbit-ai, chat message API, conversation CRUD
│   │   └── faq.py                  # /faq
│   │
│   ├── services/
│   │   ├── __init__.py
│   │   ├── email_service.py        # Brevo Transactional Email API + secure OTP generation/verification
│   │   ├── interest_matching.py    # Deterministic weighted sector matching engine
│   │   ├── college_matching.py     # Deterministic college filtering & ranking engine
│   │   ├── scholarship_matching.py # Deterministic scholarship eligibility & gap explanation engine
│   │   └── orbit_ai.py             # Scope-restricted Orbit AI service with DB grounding & rate limiting
│   │
│   ├── templates/
│   │   ├── base.html               # Master layout, theme init script, toast root, modal root
│   │   ├── components/
│   │   │   ├── navbar.html         # Public, Dashboard, and Subpage navigation variants
│   │   │   ├── footer.html         # Shared footer (FAQ link, contact email, copyright)
│   │   │   ├── disclaimer.html     # Reusable legal & data disclaimer component
│   │   │   ├── icons.html          # SVG icon macro wrapper
│   │   │   └── ui_macros.html      # Reusable avatar, badges, empty states, loading states
│   │   ├── errors/
│   │   │   ├── 400.html
│   │   │   ├── 403.html
│   │   │   ├── 404.html
│   │   │   ├── 429.html
│   │   │   └── 500.html
│   │   ├── index.html
│   │   ├── auth/
│   │   │   ├── login.html
│   │   │   └── register.html
│   │   ├── dashboard/
│   │   │   └── dashboard.html
│   │   ├── interests/
│   │   │   └── questionnaire.html
│   │   ├── sectors/
│   │   │   ├── explore.html
│   │   │   └── sector_detail.html
│   │   ├── colleges/
│   │   │   └── colleges.html
│   │   ├── scholarships/
│   │   │   └── scholarships.html
│   │   ├── orbit_ai/
│   │   │   └── chat.html
│   │   ├── profile/
│   │   │   └── profile.html
│   │   └── faq/
│   │       └── faq.html
│   │
│   └── static/
│       ├── css/
│       │   ├── tokens.css          # CSS variables (dark default, light mode, typography, spacing, radii)
│       │   ├── base.css            # Reset, layout primitives, glass panels, buttons, modals, toasts, animations
│       │   ├── components.css      # Navbar, footer, cards, forms, accordions, disclaimers
│       │   └── pages.css           # Page-specific styles (hero, dashboard, stepper, chat, profile)
│       ├── js/
│       │   ├── core.js             # Theme toggle, mobile menu, toast notifications, CSRF fetch helper, modal manager
│       │   ├── animations.js       # IntersectionObserver reveals, smooth scroll, reduced-motion respect
│       │   ├── auth.js             # OTP countdown, email validation, loading states
│       │   ├── dashboard.js        # Smooth section spy & dashboard navigation
│       │   ├── interests.js        # Multi-step questionnaire navigation, validation, result rendering
│       │   ├── sectors.js          # Live search/filter, career modal, highlight-from-query-param, bookmark toggle
│       │   ├── colleges.js         # Filter submission, college modal, bookmark toggle
│       │   ├── scholarships.js     # Eligibility form, match explanation rendering, modal, bookmark toggle
│       │   ├── orbit_ai.js         # Chat submission, markdown-safe rendering, conversation management
│       │   ├── profile.js          # Tab/section handling, email-change OTP flow, saved item removal
│       │   └── faq.js              # Accessible FAQ accordion
│       └── images/
│           └── favicon.svg         # PATHMATE brand icon
│
├── migrations/                     # Flask-Migrate / Alembic versions
├── seed/
│   ├── __init__.py
│   ├── seed_data.py                # Idempotent CLI & programmatic seeder
│   ├── sectors.json                # 10 career sectors with rating breakdown & metadata
│   ├── careers.json                # 150+ career paths (15+ per sector) with India salary estimates
│   ├── colleges.json               # 75+ colleges with verification status & source metadata
│   └── scholarships.json           # Structured scholarships (official portals + clearly marked sample fields)
│
├── tests/
│   ├── conftest.py                 # Isolated test app & in-memory/temp SQLite DB fixtures
│   ├── test_app_factory.py         # App & DB initialization, health check, error pages
│   ├── test_auth.py                # Registration, Brevo OTP flow (mocked HTTP), expiry, attempt limit, login, logout
│   ├── test_access_control.py      # Route guards, CSRF enforcement, cross-user saved item isolation
│   ├── test_profile.py             # Profile edits, password change, email-change OTP verification, saved items
│   ├── test_interest_matching.py   # Deterministic weighted scoring, normalization, tie/edge cases, DB persistence
│   ├── test_sectors_careers.py     # Explore page, 10 sectors, 150+ careers, modal/API data, bookmarking
│   ├── test_college_matching.py    # 75+ colleges, deterministic filtering/ranking, verification flags
│   ├── test_scholarship_matching.py# Deterministic eligibility, missing info detection, disclaimers
│   └── test_orbit_ai.py            # Scope enforcement, off-topic refusal, mocked AI API, DB grounding, rate limit
│
└── instance/                       # Local SQLite database (gitignored)
```

---

## 3. Master Specification Audit & Gap Resolution

Before writing any code, the specification was audited against potential architectural, database, security, and integration conflicts:

| # | Potential Issue / Conflict | Resolution in Design |
|---|---|---|
| 1 | **Python 3.15 & Package Compatibility**: Newer Python versions can fail to compile older packages without wheels. | Use modern pure-Python or wheel-backed versions in `requirements.txt` (`Flask`, `Flask-SQLAlchemy`, `Flask-Migrate`, `Flask-Login`, `Flask-WTF`, `email-validator`, `requests`, `python-dotenv`, `pytest`) and verify installation in a fresh `.venv` early in Phase 2. |
| 2 | **CSRF on JSON/AJAX Endpoints**: `Flask-WTF` `CSRFProtect` rejects `fetch()` POST/DELETE calls unless `X-CSRFToken` is supplied. | Inject `<meta name="csrf-token" content="{{ csrf_token() }}">` in `base.html`, provide a shared `apiFetch()` helper in `core.js` that attaches `X-CSRFToken` automatically, and return clean JSON `400`/`401`/`429` payloads for API routes. |
| 3 | **Email Change Security (Section 15)**: Profile lets users edit username/education/interests, while requiring verification for email changes. | Separate `POST /profile/update` (username, education, interests) from `POST /profile/email/send-otp` + `POST /profile/email/verify` using `OTPVerification(purpose="email_change")` so email cannot be hijacked without OTP verification. |
| 4 | **Dashboard Career Deep-Linking (Section 8)**: Dashboard lists 6+ emerging careers and must jump to parent sector, auto-scroll, and highlight without hardcoded per-career routes. | Query featured careers by slug from the DB (`Career` joined with `Sector`). Link to `/sectors/<sector.slug>?career=<career.slug>#career-<career.slug>`. `sectors.js` reads `?career=`, scrolls smoothly into view, applies `.career-card--highlighted`, and can open the details modal on click or highlight pulse. |
| 5 | **Interest Questionnaire Persistence & Profile Sync (Sections 9 & 15)**: Profile displays "Interests" and "Questionnaire preferences" and allows updates. | Store structured `responses_json`, `results_json`, and `updated_at` in `InterestQuestionnaire` (one active latest record or upserted per user, or history with latest fetched) and allow editing/retaking directly from `/interests` or `/profile`. |
| 6 | **Deterministic Matching vs AI (Sections 9, 12, 13, 14)**: Only Orbit AI may call an external LLM. Interest matching, college matching, and scholarship matching MUST be 100% deterministic. | Strictly isolate external AI HTTP calls to `app/services/orbit_ai.py`. Keep `interest_matching.py`, `college_matching.py`, and `scholarship_matching.py` purely deterministic Python scoring/filtering functions. |
| 7 | **Data Integrity & Verification Transparency (Sections 12, 13, 21)**: Must never fabricate official deadlines, rankings, or fees as verified. | Add explicit `verification_status` (`verified_portal`, `institutional_reference`, `sample_development`) and `source` + `last_verified_at` fields on `Sector`, `Career`, `College`, and `Scholarship`. Render clear badges ("Estimated / Sample Data" vs "Portal Reference") and reusable legal disclaimers across UI & modals. |
| 8 | **Brevo API & Orbit AI Missing Keys in Local/Dev (Sections 7, 14, 24)**: App must run cleanly when keys aren't set yet, without pretending emails were sent or crashing with 500s. | Check `BREVO_API_KEY` / `ORBIT_AI_API_KEY` cleanly in services. If missing or network fails, return structured error messages (`503`/`400`) instructing the user/admin that email/AI service is unavailable or unconfigured — NEVER fake OTP success. |
| 9 | **In-Memory Rate Limiting vs Multi-Worker / Testing**: Custom rate limits must work out-of-the-box in SQLite dev and not break `pytest`. | Implement a clean configurable rate limiter (e.g., `Flask-Limiter` or SQLite/memory sliding window decorator disabled or isolated cleanly in `TestingConfig`, while specifically testable in rate-limit tests). |
| 10 | **Icon Delivery Without External CDN Failures**: Lucide CDN can fail offline or in restricted environments. | Implement a clean SVG icon registry (`app/icons.py` + Jinja macro `icon(name, size, class_name)`) containing crisp Lucide-style vector paths so every icon renders instantaneously with zero external network dependency. |
| 11 | **Database Migration Compatibility (SQLite -> PostgreSQL)**: SQLite doesn't handle all `ALTER TABLE` ops without batch mode, and `JSON` behaves differently if raw SQL is used. | Enable `render_as_batch=True` in `migrations/env.py` for Flask-Migrate/Alembic, use SQLAlchemy `db.JSON`, `db.DateTime(timezone=True)`, explicit constraint names, and no SQLite-only SQL queries. |

---

## 4. Phased Implementation Roadmap

### Phase 1 — Planning (Current)
- Analyze full specification, finalize architecture, database design, and task boundaries.
- Produce `PROJECT_PLAN.md`, `DATABASE_DESIGN.md`, `README.md`, and `PROGRESS.md`.

### Phase 2 — Foundation
- Create `.gitignore`, `.env.example`, `requirements.txt`, `run.py`.
- Implement `app/config.py`, `app/extensions.py`, `app/__init__.py` (app factory, error pages, security headers, template context processors).
- Implement all SQLAlchemy models (`app/models/*.py`) and initialize `migrations/`.
- Implement global CSS design system (`tokens.css`, `base.css`, `components.css`, `pages.css`) with dark-default + light theme, glassmorphism, responsive breakpoints, and `prefers-reduced-motion`.
- Implement `base.html`, reusable macros (`navbar.html`, `footer.html`, `disclaimer.html`, `icons.html`, `ui_macros.html`), and `core.js` / `animations.js`.

### Phase 3 — UI (All Pages & Responsive Templates)
- Build templates for:
  - Index (`/`)
  - Auth (`/login`, `/register`)
  - Dashboard (`/dashboard` with 5 smooth-scroll sections)
  - Interest Questionnaire (`/interests` multi-step UI + results view)
  - Explore (`/explore`) & Dedicated Sector Detail (`/sectors/<slug>` + career modal)
  - Find College (`/colleges` + filter panel + college modal)
  - Scholarship Finder (`/scholarships` + questionnaire + match cards + modal)
  - Orbit AI (`/orbit-ai` chat UI + conversation list + animated Orbit visual)
  - Profile (`/profile` + edit forms + password/email security + saved items tabs)
  - FAQ (`/faq` accordion)

### Phase 4 — Backend Integration & Services
- Implement `email_service.py` (secure OTP generation, hashing, expiry, cooldown, attempt limit, Brevo API integration).
- Implement `auth.py` routes & `auth.js`.
- Implement `interest_matching.py`, `interests.py`, `interests.js`.
- Implement `explore.py` (sectors, careers, bookmark API) & `sectors.js`.
- Implement `college_matching.py`, `colleges.py`, `colleges.js`.
- Implement `scholarship_matching.py`, `scholarships.py`, `scholarships.js`.
- Implement `orbit_ai.py` service (scope gatekeeper, DB context injection, external AI API, conversation history, rate limiting) + `orbit_ai.py` routes + `orbit_ai.js`.
- Implement `profile.py` (profile update, password change, email-change OTP verification, saved items removal) + `profile.js`.
- Implement `dashboard.py`, `main.py`, `faq.py`.

### Phase 5 — Structured Seed Data
- Author `seed/sectors.json`: 10 required sectors with documented scoring dimensions.
- Author `seed/careers.json`: >= 150 structured career paths (15+ per sector) with India salary estimates, skills, certifications, roadmaps, stress, timings, environment, ratings.
- Author `seed/colleges.json`: >= 75 Indian colleges spanning states, cities, types, budgets, and career paths, with transparent `verification_status` and `source`.
- Author `seed/scholarships.json`: Real Indian scholarship schemes (NSP, AICTE, DST INSPIRE, state/central schemes) with official portal links and clearly marked sample/unverified fields where deadlines/amounts vary annually.
- Build idempotent `seed/seed_data.py` (runnable via `flask seed` or `python -m seed.seed_data`) that upserts without creating duplicates.

### Phase 6 — Automated & Manual Browser Testing
- Build comprehensive `pytest` suite in `tests/` covering all models, auth/OTP, access control, CSRF, deterministic matching engines, Orbit AI scope/mocking, and saved items.
- Run the live Flask server and inspect all pages & flows in a real browser across Desktop and Mobile viewports.

### Phase 7 — Finalization
- Audit responsiveness, keyboard accessibility, ARIA attributes, animations, `prefers-reduced-motion`, and security headers.
- Verify no secrets or `.env` or `instance/*.db` are tracked by Git.
- Finalize `README.md`, `PROGRESS.md`, and run final full test pass.

---

## 5. Controlled Swarm Implementation Boundaries & Exclusive File Ownership

To support conflict-free parallel or sequential module implementation (e.g., Swarm workers or phased subagents), every file has **one exclusive owner**:

| Workstream / Role | Exclusive File Ownership | Dependencies / Interface Contract |
|---|---|---|
| **Core Platform & Foundation** | `run.py`, `requirements.txt`, `.env.example`, `.gitignore`, `app/__init__.py`, `app/config.py`, `app/extensions.py`, `app/icons.py`, `app/models/*`, `migrations/*` | Defines Flask app factory, extensions (`db`, `login_manager`, `csrf`), and ORM models. Must finish before feature routes/services run integration tests. |
| **Design System & Shared UI** | `app/static/css/*`, `app/static/js/core.js`, `app/static/js/animations.js`, `app/static/images/*`, `app/templates/base.html`, `app/templates/components/*`, `app/templates/errors/*` | Defines CSS tokens, glassmorphism cards, modals, toasts, disclaimer macro, and `apiFetch()`. |
| **Auth, Main, Dashboard, Profile & FAQ** | `app/services/email_service.py`, `app/routes/main.py`, `app/routes/auth.py`, `app/routes/dashboard.py`, `app/routes/profile.py`, `app/routes/faq.py`, `app/templates/index.html`, `app/templates/auth/*`, `app/templates/dashboard/*`, `app/templates/profile/*`, `app/templates/faq/*`, `app/static/js/auth.js`, `app/static/js/dashboard.js`, `app/static/js/profile.js`, `app/static/js/faq.js` | Consumes `User`, `UserProfile`, `OTPVerification`, `Saved*`, `Sector`, `Career`. |
| **Interests & Career Explorer** | `app/services/interest_matching.py`, `app/routes/interests.py`, `app/routes/explore.py`, `app/templates/interests/*`, `app/templates/sectors/*`, `app/static/js/interests.js`, `app/static/js/sectors.js` | Consumes `Sector`, `Career`, `InterestQuestionnaire`, `SavedCareer`. |
| **Colleges & Scholarships** | `app/services/college_matching.py`, `app/services/scholarship_matching.py`, `app/routes/colleges.py`, `app/routes/scholarships.py`, `app/templates/colleges/*`, `app/templates/scholarships/*`, `app/static/js/colleges.js`, `app/static/js/scholarships.js` | Consumes `College`, `Scholarship`, `SavedCollege`, `SavedScholarship`. |
| **Orbit AI** | `app/services/orbit_ai.py`, `app/routes/orbit_ai.py`, `app/templates/orbit_ai/*`, `app/static/js/orbit_ai.js` | Consumes `OrbitConversation`, `OrbitMessage`, and read-only queries on `Sector`, `Career`, `College`, `Scholarship`. |
| **Seed Data** | `seed/*` | Populates `Sector`, `Career`, `College`, `Scholarship` idempotently. |
| **QA & Test Suite** | `tests/*` | Verifies every workstream end-to-end against an isolated test DB. |

---

## 6. External Environment Variables

- `FLASK_ENV`: `development` | `production` | `testing`
- `SECRET_KEY`: Cryptographically random Flask session/CSRF secret
- `DATABASE_URL`: Optional SQLAlchemy URI (defaults to `sqlite:///instance/pathmate.db`, supports `postgresql://...`)
- `BREVO_API_KEY`: Brevo transactional email API key
- `BREVO_SENDER_EMAIL`: Verified Brevo sender address
- `BREVO_SENDER_NAME`: Sender display name (e.g., `PATHMATE`)
- `ORBIT_AI_PROVIDER`: `gemini` or `openai` (default auto-detected or `gemini`)
- `ORBIT_AI_API_KEY`: External AI API key
- `ORBIT_AI_MODEL`: Model identifier (e.g., `gemini-2.5-flash` or `gpt-4o-mini`)
- `ORBIT_AI_BASE_URL`: Optional custom OpenAI-compatible base URL
