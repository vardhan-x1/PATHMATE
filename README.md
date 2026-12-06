

# PATHMATE — Your Future, Your Path

\<p align="center">
&#x20; \<strong>A personalized career guidance platform designed to help students discover their future.\</strong>
\</p>

\<p align="center">
&#x20; \<img src="[https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white](https://img.shields.io/badge/Python-3776AB?style=for-the-badge\&logo=python\&logoColor=white)" alt="Python"/>
&#x20; \<img src="[https://img.shields.io/badge/Flask-000000?style=for-the-badge&logo=flask&logoColor=white](https://img.shields.io/badge/Flask-000000?style=for-the-badge\&logo=flask\&logoColor=white)" alt="Flask"/>
&#x20; \<img src="[https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white](https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge\&logo=postgresql\&logoColor=white)" alt="PostgreSQL"/>
&#x20; \<img src="[https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black](https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge\&logo=javascript\&logoColor=black)" alt="JavaScript"/>
&#x20; \<img src="[https://img.shields.io/badge/AI-Gemini-8E75B2?style=for-the-badge](https://img.shields.io/badge/AI-Gemini-8E75B2?style=for-the-badge)" alt="Gemini AI"/>
\</p>

\<p align="center">
&#x20; \<a href="[https://github.com/vardhanx1-lgtm/PATHMATE](https://github.com/vardhanx1-lgtm/PATHMATE)">Repository\</a> •
&#x20; \<a href="#features">Features\</a> •
&#x20; \<a href="#installation">Installation\</a> •
&#x20; \<a href="#screenshots">Screenshots\</a>
\</p>

---

## Overview

**PATHMATE** is a career guidance platform built to help students explore career opportunities, identify suitable fields, and make informed decisions about their academic and professional futures.

With personalized interest matching, career exploration, college and scholarship discovery, and an AI-powered assistant, PATHMATE brings essential career guidance resources into one platform.

## Screenshots

\<!-- Add real screenshots to docs/screenshots/ -->

| Homepage | Dashboard |
| -------- | --------- |
|          |           |

| Career Exploration | Orbit AI |
| ------------------ | -------- |
|                    |          |

## Features

- **Personalized Career Exploration** — Discover careers and sectors based on your interests.
- **Interest Questionnaire** — Explore potential career paths through interest-based matching.
- **College Discovery** — Explore colleges and find suitable options.
- **Scholarship Discovery** — Browse scholarship opportunities.
- **Orbit AI** — AI-powered assistant for career-related questions.
- **Saved Items** — Save careers, colleges, and scholarships for later.
- **User Authentication** — Account registration, login, and email OTP verification.
- **Personalized Dashboard** — Access career guidance features from a unified dashboard.
- **Theme Customization** — Dark and light modes.

## Tech Stack

| Technology        | Purpose                   |
| ----------------- | ------------------------- |
| Python            | Backend programming       |
| Flask             | Web application framework |
| HTML5             | Page structure            |
| CSS3              | Styling and responsive UI |
| JavaScript        | Frontend interactions     |
| PostgreSQL        | Relational database       |
| SQLAlchemy        | Database ORM              |
| Alembic           | Database migrations       |
| Google Gemini API | Orbit AI                  |
| Brevo API         | Email delivery            |
| Pytest            | Automated testing         |

## Project Structure

```text
PATHMATE/
├── app/
│   ├── models/       # Database models
│   ├── routes/       # Application routes
│   ├── services/     # Business logic
│   ├── static/       # CSS, JavaScript, images
│   └── templates/    # HTML templates
├── migrations/       # Database migrations
├── seed/             # Seed data
├── tests/            # Automated tests
├── .env.example      # Environment template
├── .gitignore
├── requirements.txt
├── run.py
└── README.md
```

## Installation

### Prerequisites

- Python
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

Create a local `.env` file from the example:

```bash
cp .env.example .env
```

Configure the required database, email, AI, and application settings in `.env`.

**Never commit your `.env` file or expose API keys.**

### 5. Apply database migrations

Run the database migration command configured for the project.

### 6. Start the application

```bash
python run.py
```

Open the local application URL shown in your terminal.

## Testing

Run the test suite:

```bash
pytest
```

## Environment Configuration

The `.env.example` file contains the environment variable names required by PATHMATE.

Configure your own credentials for:

- Database connection
- Application secret key
- Brevo email API
- Google Gemini API

Do not publish real credentials.

## Roadmap

- [x] Core career guidance platform
- [x] Career, college, and scholarship exploration
- [x] Orbit AI integration
- [x] PostgreSQL database integration
- [x] Automated tests
- [ ] Public deployment
- [ ] Further UI improvements

## License

This project is distributed under the license specified in the `LICENSE` file.

## Author

**Vardhan**

GitHub: [@vardhanx1-lgtm](https://github.com/vardhanx1-lgtm)

---

\<p align="center">
&#x20; \<strong>PATHMATE — Your Future, Your Path.\</strong>
\</p>
