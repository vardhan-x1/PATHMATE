# PATHMATE
AI-powered career exploration and guidance platform
# PATHMATE — Career Guidance Platform

PATHMATE is a career guidance web application designed to help students explore career opportunities, discover suitable sectors, and make informed decisions about their future.

## Features

- User registration and authentication with email OTP verification
- Career exploration and sector discovery
- Career, college, and scholarship information
- Interest-based career guidance
- Personalized dashboard
- Save careers and other useful resources
- Orbit AI — AI-powered career guidance assistant
- Dark and light themes

## Tech Stack

- **Backend:** Python, Flask
- **Frontend:** HTML, CSS, JavaScript
- **Database:** PostgreSQL (Neon), SQLite for local development
- **AI:** Google Gemini API
- **Email:** Brevo API
- **Migrations:** Alembic / Flask-Migrate

## Getting Started

### Prerequisites

- Python 3
- Git
- PostgreSQL database or SQLite
- API credentials for services used by the application

### Installation

1. Clone the repository:

   ```bash
   git clone https://github.com/vardhanx1-lgtm/PATHMATE.git
   cd PATHMATE
   ```

2. Create a virtual environment:

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   ```

3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Configure environment variables by creating a `.env` file based on `.env.example`.

5. Run database migrations if required:

   ```bash
   flask db upgrade
   ```

6. Start the application using the project's configured Flask entry point.

## Environment Variables

PATHMATE requires environment variables for database configuration, email delivery, and AI integration.

Refer to `.env.example` for the required variable names.

**Never commit your `.env` file or API keys.**

## Project Status

PATHMATE is an ongoing student project. Features and improvements are being developed.

## License

This project is licensed under the MIT License. See the `LICENSE` file for details.
