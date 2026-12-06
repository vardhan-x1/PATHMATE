# PATHMATE 2.0

**"Not all paths are written. Some are discovered."**

PATHMATE 2.0 is a full-stack career discovery and educational guidance platform built with **Python**, **Flask**, **SQLAlchemy**, **Jinja2**, and **Vanilla JavaScript**. It helps students discover career sectors through a deterministic weighted questionnaire, explore 150+ structured career paths across 10 sectors, search and filter 75+ colleges, check potential eligibility for scholarships, bookmark opportunities, and consult **Orbit AI** for career and educational guidance.

---

## Core Features

- **Dark-First Glassmorphic UI:** Responsive design across desktop, tablet, and mobile with persistent dark/light theme switching and `prefers-reduced-motion` support.
- **Verified OTP Authentication:** Email-verified registration via **Brevo Transactional Email API** with cryptographically secure 6-digit OTPs, expiry, resend cooldown, attempt limits, and CSRF protection.
- **Deterministic Interest Questionnaire:** Multi-step assessment evaluating education, subjects, interests, work hours, stress tolerance, work environment, and salary preferences using a weighted scoring engine (`app/services/interest_matching.py`) with explainable match reasons.
- **10 Career Sectors & 150+ Career Paths:** Dynamic sector pages featuring India salary estimates, required skills, certifications, career roadmaps, stress/work-timing estimates, automation exposure assessments, and bookmarking.
- **College Discovery:** Deterministic filtering and ranking across 75+ colleges by career path, course, state, city, college type, annual fee budget, and rating, with explicit provenance and verification badges.
- **Scholarship Finder:** Deterministic eligibility matching against structured scholarship rules, explaining match reasons, missing criteria, required documents, and official application portal links.
- **Orbit AI Assistant:** Scope-restricted career and education AI assistant backed by structured PATHMATE database context, server-side API calls, input validation, rate limiting, and conversation history.
- **Private Student Profile:** Manage username, education details, interests, password changes, OTP-verified email updates, and saved careers, colleges, and scholarships.

---

## Tech Stack

- **Backend:** Python 3, Flask, Flask-SQLAlchemy, Flask-Migrate, Flask-Login, Flask-WTF
- **Database:** SQLite (dev) / PostgreSQL-compatible SQLAlchemy ORM
- **Frontend:** HTML5, CSS3 (custom properties), Vanilla JavaScript, Jinja2, inline Lucide-compatible SVG icons
- **External Integrations:** Brevo API (OTP emails), Gemini / OpenAI-compatible API (Orbit AI)
- **Testing:** `pytest`

---

## Setup & Installation (Linux / Fedora)

### 1. Prerequisites
```bash
sudo dnf install python3 python3-pip git
```

### 2. Clone & Create Virtual Environment
```bash
git clone <repository-url> PATHMATE
cd PATHMATE
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure Environment Variables
```bash
cp .env.example .env
```
Edit `.env` and configure:
- `SECRET_KEY` — Generate a secure key: `python3 -c "import secrets; print(secrets.token_hex(32))"`
- `BREVO_API_KEY`, `BREVO_SENDER_EMAIL`, `BREVO_SENDER_NAME` — Required to send registration and email-change OTP emails
- `ORBIT_AI_PROVIDER`, `ORBIT_AI_API_KEY`, `ORBIT_AI_MODEL` — Required for live Orbit AI responses

### 5. Initialize Database & Seed Data
```bash
flask --app run.py db upgrade
python -m seed.seed_data
```

### 6. Run the Application
```bash
python run.py
```
Open `http://127.0.0.1:5000` in your browser.

---

## Running Tests

```bash
pytest -v
```

---

## Contact & Disclaimer

- **Support Email:** `pathmate.help@gmail.com`
- **Disclaimer:** PATHMATE provides educational and career guidance for informational purposes only. Salary ranges, ratings, demand/automation assessments, college fees, and scholarship details are estimates or reference records and are not guaranteed. Always verify details directly with official institutions and scholarship portals.
