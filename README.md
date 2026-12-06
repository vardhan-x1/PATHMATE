
<div align="center">

# PATHMATE

### Your Future. Your Path.

*A personalized career guidance platform for discovering possibilities, exploring opportunities, and shaping your future.*

[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-Web_Framework-202020?style=flat-square&logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-4169E1?style=flat-square&logo=postgresql&logoColor=white)](https://postgresql.org)
[![JavaScript](https://img.shields.io/badge/JavaScript-ES6+-F7DF1E?style=flat-square&logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
[![Gemini](https://img.shields.io/badge/Gemini-AI_Assistant-8E75B2?style=flat-square&logo=googlegemini&logoColor=white)](https://ai.google.dev/)

[Explore Repository](https://github.com/vardhanx1-lgtm/PATHMATE) · [Report an Issue](https://github.com/vardhanx1-lgtm/PATHMATE/issues)

</div>

---

## ◈ About

PATHMATE is a career guidance platform designed to help students navigate the journey from academic interests to career opportunities.

It brings career exploration, interest-based recommendations, college discovery, scholarship information, and AI-powered guidance into a unified experience.

The goal is simple: make career discovery more accessible, organized, and personalized.

## ◈ Core Features

| Feature | Description |
|:--|:--|
| <img src="https://raw.githubusercontent.com/lucide-icons/lucide/main/icons/compass.svg" width="20" height="20" alt="Compass"/> **Career Exploration** | Explore career sectors and detailed career paths. |
| <img src="https://raw.githubusercontent.com/lucide-icons/lucide/main/icons/target.svg" width="20" height="20" alt="Target"/> **Interest Matching** | Discover career directions based on personal interests. |
| <img src="https://raw.githubusercontent.com/lucide-icons/lucide/main/icons/graduation-cap.svg" width="20" height="20" alt="Graduation cap"/> **College Discovery** | Explore colleges and potential academic opportunities. |
| <img src="https://raw.githubusercontent.com/lucide-icons/lucide/main/icons/award.svg" width="20" height="20" alt="Award"/> **Scholarship Discovery** | Find scholarship opportunities for students. |
| <img src="https://raw.githubusercontent.com/lucide-icons/lucide/main/icons/sparkles.svg" width="20" height="20" alt="Sparkles"/> **Orbit AI** | Get AI-assisted answers to career-related questions. |
| <img src="https://raw.githubusercontent.com/lucide-icons/lucide/main/icons/bookmark.svg" width="20" height="20" alt="Bookmark"/> **Saved Items** | Keep track of saved careers, colleges, and scholarships. |
| <img src="https://raw.githubusercontent.com/lucide-icons/lucide/main/icons/shield-check.svg" width="20" height="20" alt="Shield"/> **Authentication** | User accounts with email OTP verification. |
| <img src="https://raw.githubusercontent.com/lucide-icons/lucide/main/icons/moon.svg" width="20" height="20" alt="Moon"/> **Theme System** | Dark and light appearance modes. |

## ◈ Technology Stack

| Layer | Technologies |
|:--|:--|
| Backend | Python, Flask |
| Frontend | HTML5, CSS3, JavaScript |
| Database | PostgreSQL, Neon |
| ORM | SQLAlchemy |
| Database Migrations | Alembic |
| AI Integration | Google Gemini API |
| Email Service | Brevo API |
| Testing | Pytest |
| Version Control | Git, GitHub |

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

| Milestone | Status |
|:--|:--:|
| Core platform and UI | Complete |
| Career, college, and scholarship discovery | Complete |
| Authentication and user profiles | Complete |
| Orbit AI integration | Complete |
| PostgreSQL integration | Complete |
| Automated testing | Complete |
| UI refinement | In progress |
| Public cloud deployment | Planned |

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

| Configuration | Purpose |
|:--|:--|
| `DATABASE_URL` | Database connection |
| `SECRET_KEY` | Flask session security |
| `BREVO_API_KEY` | Email delivery |
| `ORBIT_AI_MODEL` | AI model configuration |
| `ORBIT_AI_BASE_URL` | AI provider endpoint |

Actual variable names and required settings should follow the project's `.env.example`.

## ◈ License

PATHMATE is intended to be released under the **MIT License**. See `LICENSE` for the license terms.

## ◈ Author

**Vardhan**

[GitHub Profile](https://github.com/vardhanx1-lgtm)

---

<div align="center">

### PATHMATE

*Discover your interests. Explore your options. Shape your future.*

</div>
