# Portfolio Website (FastAPI)

Dynamic portfolio website migrated from Django to **FastAPI + SQLAlchemy 2.0 + Jinja2**, preserving the dark-themed design and replicating all Django models, validations, ordering, file cleanup signals, and orphan `Technology` cleanup.

## Features

- **Faithful Data Model Migration**: `User`, `UserProfile`, `Experience`, `Skill` (0–100 validation), `Tool` (`.svg/.png/.jpg/.jpeg` validation), `Technology`, `Project`, `ProjectTechnology` (ordered M2M with uniqueness constraint), and `Contact`.
- **Automatic File & Orphan Cleanup** (SQLAlchemy Session Event Listeners):
  - Replacing `image1`, `image2`, `cv`, `Tool.image`, or `Project.image` deletes the old file from disk only after the database transaction commits.
  - Deleting a `UserProfile`, `Tool`, or `Project` deletes its associated media files after commit.
  - Adding/updating/removing `ProjectTechnology` links or deleting a `Project` automatically prunes any orphaned `Technology` records before commit.
- **Server-Rendered Dynamic Portfolio**:
  - `/` renders the default portfolio (`DEFAULT_USERNAME`, default `dehemi`).
  - `/u/{username}` supports multiple user portfolios.
  - `/contact` saves contact form submissions into `Contact` (works with both AJAX and standard HTML form POST).
  - `/cv` downloads the uploaded CV file.
- **Built-in Dark-Themed Admin Dashboard** (`/admin`):
  - Session-authenticated dashboard to manage Profile & CV, Experiences, Skills, Tools, Projects (+ ordered technologies), and Contact Messages.
- **REST API + Swagger Docs** (`/docs`, `/api/...`):
  - Public endpoints: `GET /api/portfolio`, `GET /api/portfolio/{username}`, `GET /api/technologies`, `POST /api/contact`.
  - Authenticated CRUD endpoints (via `POST /api/auth/token`): Profile, Experiences, Skills, Tools, Projects, and Contacts.

## Quick Start

```powershell
# 1. Activate the virtual environment
.\.venv\Scripts\Activate.ps1

# 2. (Optional) Copy .env.example to .env and customize SECRET_KEY / ADMIN_PASSWORD / DATABASE_URL
Copy-Item .env.example .env

# 3. Run the FastAPI server (auto-creates tables & seeds data on first start)
uvicorn app.main:app --reload
```

Open:
- Portfolio: `http://127.0.0.1:8000/`
- Admin Panel: `http://127.0.0.1:8000/admin` (default login: `dehemi` / `changeme123`)
- API Docs (Swagger UI): `http://127.0.0.1:8000/docs`

## Database Migrations (Alembic)

Alembic is configured in `alembic.ini` and `alembic/env.py` to read `DATABASE_URL` from `.env` (`app/config.py`) and auto-detect model changes from `app/models.py` (with `render_as_batch=True` for SQLite compatibility and native DDL for PostgreSQL).

| Django Command | FastAPI / Alembic Equivalent |
| --- | --- |
| `python manage.py makemigrations -n "..."` | `alembic revision --autogenerate -m "describe change"` |
| `python manage.py migrate` | `alembic upgrade head` |
| `python manage.py showmigrations` | `alembic history` / `alembic current` |
| Roll back one migration | `alembic downgrade -1` |
| Check for unmigrated model changes | `alembic check` |

## Switching to PostgreSQL

1. Install the PostgreSQL driver:
   ```powershell
   pip install "psycopg[binary]"
   ```
2. Set `DATABASE_URL` in `.env`:
   ```env
   DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/portfolio_db
   ```
3. Run migrations and (optionally) seed initial data:
   ```powershell
   alembic upgrade head
   python -m app.seed
   ```

## Running Tests

```powershell
.\.venv\Scripts\pytest.exe -v
```
