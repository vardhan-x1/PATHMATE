<div align="center">

# PATHMATE

### Your Future. Your Path.

_A personalized career guidance platform for discovering possibilities, exploring opportunities, and shaping your future._

[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-Web_Framework-202020?style=flat-square&logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-4169E1?style=flat-square&logo=postgresql&logoColor=white)](https://postgresql.org)
[![JavaScript](https://img.shields.io/badge/JavaScript-ES6+-F7DF1E?style=flat-square&logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
[![Gemini](https://img.shields.io/badge/Gemini-AI_Assistant-8E75B2?style=flat-square&logo=googlegemini&logoColor=white)](https://ai.google.dev/)

[🌐 Live Demo](https://pathmate-rxk0.onrender.com) · [Explore Repository](https://github.com/vardhanx1-lgtm/PATHMATE) · [Report an Issue](https://github.com/vardhanx1-lgtm/PATHMATE/issues)

</div>

---

## ◈ About

<p align="center">
  <a href="https://pathmate-rxk0.onrender.com">
    <strong>🌐 Live Demo — PATHMATE</strong>
  </a>
</p>

PATHMATE is a career guidance platform designed to help students navigate the journey from academic interests to career opportunities.

It brings career exploration, interest-based recommendations, college discovery, scholarship information, and AI-powered guidance into a unified experience.

The goal is simple: make career discovery more accessible, organized, and personalized.

## ◈ Core Features

## ✦ Features

<table>
  <tr>
    <td align="center" width="60"><img src="https://cdn.jsdelivr.net/npm/lucide-static@latest/icons/compass.svg" width="24" height="24" alt="Career Discovery"></td>
    <td><b>Career Discovery</b><br>Explore career paths across multiple sectors.</td>
  </tr>
  <tr>
    <td align="center"><img src="https://cdn.jsdelivr.net/npm/lucide-static@latest/icons/target.svg" width="24" height="24" alt="Career Matching"></td>
    <td><b>Interest-Based Matching</b><br>Discover careers that align with your interests and preferences.</td>
  </tr>
  <tr>
    <td align="center"><img src="https://cdn.jsdelivr.net/npm/lucide-static@latest/icons/graduation-cap.svg" width="24" height="24" alt="College Discovery"></td>
    <td><b>College Discovery</b><br>Find colleges and explore educational opportunities.</td>
  </tr>
  <tr>
    <td align="center"><img src="https://cdn.jsdelivr.net/npm/lucide-static@latest/icons/award.svg" width="24" height="24" alt="Scholarships"></td>
    <td><b>Scholarship Explorer</b><br>Discover scholarship opportunities for your education.</td>
  </tr>
  <tr>
    <td align="center"><img src="https://cdn.jsdelivr.net/npm/lucide-static@latest/icons/sparkles.svg" width="24" height="24" alt="Orbit AI"></td>
    <td><b>Orbit AI</b><br>Get AI-powered career guidance and answers.</td>
  </tr>
  <tr>
    <td align="center"><img src="https://cdn.jsdelivr.net/npm/lucide-static@latest/icons/bookmark.svg" width="24" height="24" alt="Saved Items"></td>
    <td><b>Saved Items</b><br>Save careers, colleges, and scholarships for later.</td>
  </tr>
  <tr>
    <td align="center"><img src="https://cdn.jsdelivr.net/npm/lucide-static@latest/icons/shield-check.svg" width="24" height="24" alt="Authentication"></td>
    <td><b>Secure Authentication</b><br>Email OTP verification and account management.</td>
  </tr>
  <tr>
    <td align="center"><img src="https://cdn.jsdelivr.net/npm/lucide-static@latest/icons/moon.svg" width="24" height="24" alt="Theme"></td>
    <td><b>Theme Support</b><br>Minimal dark and light themes.</td>
  </tr>
</table>

## ◈ Technology Stack

| Layer               | Technologies            |
| :------------------ | :---------------------- |
| Backend             | Python, Flask           |
| Frontend            | HTML5, CSS3, JavaScript |
| Database            | PostgreSQL, Neon        |
| ORM                 | SQLAlchemy              |
| Database Migrations | Alembic                 |
| AI Integration      | Google Gemini API       |
| Email Service       | Brevo API               |
| Testing             | Pytest                  |
| Version Control     | Git, GitHub             |

## ◈ Architecture

```text
PATHMATE
│
├── Application Layer
│   ├── Flask Routes
│   ├── Authentication
│   └── Application Factory
│
├── Service Layer
│   ├── Career Matching
│   ├── College Matching
│   ├── Scholarship Matching
│   ├── Email Service
│   └── Orbit AI
│
├── Data Layer
│   ├── SQLAlchemy Models
│   ├── PostgreSQL
│   ├── Alembic Migrations
│   └── Seed Data
│
└── Presentation Layer
    ├── Jinja Templates
    ├── CSS
    ├── JavaScript
    └── SVG Icons
```

## ◈ Project Structure

```text
PATHMATE/
├── app/
│   ├── models/          # Database models
│   ├── routes/          # Flask routes
│   ├── services/        # Core business logic
│   ├── static/
│   │   ├── css/         # Stylesheets
│   │   ├── js/          # Frontend scripts
│   │   └── images/      # Visual assets
│   └── templates/       # Jinja HTML templates
│
├── migrations/           # Alembic migrations
├── seed/                 # Dataset and seed scripts
├── tests/                # Automated test suite
│
├── .env.example          # Environment template
├── .gitignore
├── requirements.txt
├── run.py
└── README.md
```

## ◈ Roadmap

PATHMATE is being developed iteratively, with a focus on functionality, reliability, and a polished user experience.

```mermaid
flowchart TD
    A["Foundation & Core UI"] --> B["Career Discovery"]
    B --> C["Authentication & User Profiles"]
    C --> D["Interest Matching"]
    D --> E["Orbit AI Integration"]
    E --> F["PostgreSQL & Testing"]
    F --> G["UI Refinement"]
    G --> H["Cloud Deployment"]

    classDef completed fill:#263B32,stroke:#8BAF9A,color:#E5F3E9
    classDef ongoing fill:#34352B,stroke:#B6AD7A,color:#F5F0D7
    classDef future fill:#252D3B,stroke:#8298BC,color:#E3ECFA

    class A,B,C,D,E,F completed
    class G ongoing
    class H future
```

| Milestone                                  |   Status    |
| :----------------------------------------- | :---------: |
| Core platform and UI                       |  Complete   |
| Career, college, and scholarship discovery |  Complete   |
| Authentication and user profiles           |  Complete   |
| Orbit AI integration                       |  Complete   |
| PostgreSQL integration                     |  Complete   |
| Automated testing                          |  Complete   |
| UI refinement                              | In progress |
| Public cloud deployment                    |   Planned   |

## ◈ Getting Started

### Prerequisites

- Python 3.12+
- Git
- PostgreSQL database

### 1. Clone the repository

```bash
git clone https://github.com/vardhanx1-lgtm/PATHMATE.git
cd PATHMATE
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Linux:

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Configure your database, application secret, email provider, and AI provider credentials in `.env`.

> **Security Notice:** Never commit `.env` files, API keys, database credentials, or other sensitive information.

### 5. Apply database migrations

```bash
flask db upgrade
```

### 6. Run the application

```bash
python run.py
```

Open the local URL displayed in the terminal.

## ◈ Testing

Run the automated test suite:

```bash
pytest
```

## ◈ Environment Variables

Use `.env.example` as the configuration reference.

| Configuration       | Purpose                |
| :------------------ | :--------------------- |
| `DATABASE_URL`      | Database connection    |
| `SECRET_KEY`        | Flask session security |
| `BREVO_API_KEY`     | Email delivery         |
| `ORBIT_AI_MODEL`    | AI model configuration |
| `ORBIT_AI_BASE_URL` | AI provider endpoint   |

Actual variable names and required settings should follow the project's `.env.example`.

## ◈ License

PATHMATE is intended to be released under the **MIT License**. See `LICENSE` for the license terms.

## ◈ Author

**Vardhan**

[GitHub Profile](https://github.com/vardhanx1-lgtm)

---

<div align="center">

### PATHMATE

_Discover your interests. Explore your options. Shape your future._

</div>
