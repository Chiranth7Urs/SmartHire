# SmartHire – Intelligent Recruitment Management System

**SmartHire** is a full-stack web application built with Python, Flask, SQLAlchemy, and Bootstrap 5 that connects **students / job seekers**, **recruiters**, and **administrators** on one centralized, role-based recruitment platform featuring **explainable rule-based skill matching**.

---

## 1. Problem Statement & Project Objectives

### Problem Statement
Campus placements and entry-level hiring often rely on scattered spreadsheets, static job boards, and unstructured email threads. Students struggle to identify which openings match their actual skills, while recruiters spend excessive time filtering candidates manually and updating application statuses inconsistently.

### Project Objectives
- Provide a unified, role-based recruitment portal for Students, Recruiters, and Administrators.
- Implement a transparent, explainable rule-based skill-matching engine showing exact match percentages, matched skills, and missing skills.
- Support structured student profiles and secure PDF resume uploads with strict server-side validation and private access controls.
- Give recruiters end-to-end tools to publish openings, review applicants, update statuses, and inspect recruitment analytics.
- Provide administrators with platform-wide moderation, user management, and analytics dashboards.
- Expose a clean REST API under `/api/v1/` alongside server-rendered Jinja2 templates.

---

## 2. Key Features

- **Student / Job Seeker Module**:
  - Secure registration, login, and password management
  - Structured profile editor (headline, bio, skills, education, experience, projects, certifications, portfolio links) with completion percentage indicator
  - Private PDF resume upload, download, and deletion (validated by extension, `%PDF-` file signature, and 5 MB limit)
  - Job search & multi-filter browsing (keyword, company, location, job type, skill)
  - Dedicated Recommended Jobs page ranked by explainable skill match
  - One-click application with duplicate prevention and real-time status tracking
  - In-app notifications and Chart.js dashboard overview

- **Recruiter Module**:
  - Company profile management with logo upload
  - Full job posting lifecycle (create, edit, close/reopen, delete) with required skills and deadlines
  - Applicant review workspace with candidate profiles, skill-match breakdown, secure resume downloads, and status updates (`Pending`, `Under Review`, `Shortlisted`, `Rejected`, `Hired`)
  - Automated notifications sent to students upon status updates
  - Recruitment analytics powered by Chart.js

- **Administrator Module**:
  - Platform-wide KPI dashboard and Chart.js analytics
  - Student and recruiter account management (search, filter, activate/deactivate)
  - Job moderation (open/close/delete) and application oversight
  - Contact inquiry review

- **Explainable Rule-Based Skill Matching (`app/services/matching.py`)**:
  - Normalizes student and job skills (case-insensitive, trimmed whitespace)
  - Computes: `Match Percentage = (Number of Matched Required Skills / Total Required Skills) × 100`
  - Lists matched skills, missing skills, and a clear explanation string (no black-box AI claims)

---

## 3. Technology Stack

- **Frontend**: HTML5, CSS3, Bootstrap 5, Bootstrap Icons, JavaScript, Chart.js
- **Backend**: Python 3, Flask, Flask-SQLAlchemy, Flask-Login, Flask-WTF, WTForms, Werkzeug, Flask-Migrate
- **Database**: SQLite (default for local setup); configurable via `DATABASE_URL` for MySQL / PostgreSQL later
- **Testing**: Pytest

---

## 4. System Architecture & Folder Structure

SmartHire uses the **Flask Application Factory** pattern (`create_app`) with modular Blueprints (`public`, `auth`, `student`, `recruiter`, `admin`, `api`), a dedicated matching/security service layer, and SQLAlchemy ORM models.

```text
SmartHire/
├── app/
│   ├── __init__.py
│   ├── extensions.py
│   ├── forms.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── job.py
│   │   └── notification.py
│   ├── routes/
│   │   ├── public.py
│   │   ├── auth.py
│   │   ├── student.py
│   │   ├── recruiter.py
│   │   ├── admin.py
│   │   └── api.py
│   ├── services/
│   │   ├── matching.py
│   │   ├── security.py
│   │   ├── job_queries.py
│   │   └── seed.py
│   ├── templates/
│   │   ├── base.html
│   │   ├── dashboard_base.html
│   │   ├── components/
│   │   ├── public/
│   │   ├── auth/
│   │   ├── student/
│   │   ├── recruiter/
│   │   ├── admin/
│   │   └── errors/
│   └── static/
│       ├── css/style.css
│       ├── js/main.js
│       └── uploads/
├── migrations/
├── tests/
├── config.py
├── run.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## 5. Database Overview

Primary SQLAlchemy models:
1. **`User`**: Account credentials (`email`, Werkzeug `password_hash`), `full_name`, `role` (`student`, `recruiter`, `admin`), `is_active`, timestamps.
2. **`StudentProfile`**: One-to-one with `User`; stores headline, contact info, comma-separated `skills`, JSON lists for education/experience/projects/certifications, social URLs, and private PDF resume metadata.
3. **`RecruiterProfile`**: One-to-one with `User`; stores company name, tagline, description, industry, size, website, location, and logo filename.
4. **`Job`**: Belongs to a recruiter `User`; stores title, description, requirements, `required_skills`, location, salary range, `job_type`, `experience_level`, `deadline`, and `status` (`open`/`closed`).
5. **`Application`**: Links `Job` and student `User` with a unique constraint `(job_id, student_id)` preventing duplicate applications, plus `status`, `match_score`, `cover_letter`, and `recruiter_notes`.
6. **`Notification`**: Stores user notifications (`title`, `message`, `category`, `link_url`, `is_read`).

---

## 6. Installation & Setup (Windows)

1. **Create and activate a virtual environment**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```
3. **Configure environment variables**:
   Copy `.env.example` to `.env` and customize `SECRET_KEY` and admin credentials if desired:
   ```powershell
   Copy-Item .env.example .env
   ```
   To use MySQL later, update `DATABASE_URL` in `.env` (for example `mysql+pymysql://user:password@localhost:3306/smarthire`).

4. **Initialize and seed the database**:
   ```powershell
   $env:FLASK_APP = "run.py"
   .\.venv\Scripts\flask.exe init-db
   .\.venv\Scripts\flask.exe seed-db
   ```
   *(The `seed-db` command is idempotent and can be re-run safely without duplicating demo records.)*

5. **Run the application**:
   ```powershell
   .\.venv\Scripts\python.exe run.py
   ```
   Open in your browser: `http://127.0.0.1:5000`

---

## 7. Demo Accounts

After running `flask seed-db`:

### Student Accounts
- **Email**: `aarav.sharma@student.smarthire.demo` | **Password**: `Student@123`
- **Email**: `priya.nair@student.smarthire.demo` | **Password**: `Student@123`
- **Email**: `rohan.verma@student.smarthire.demo` | **Password**: `Student@123`

### Recruiter Accounts
- **Email**: `hr@technova.smarthire.demo` | **Password**: `Recruiter@123` *(TechNova Solutions)*
- **Email**: `talent@cloudpeak.smarthire.demo` | **Password**: `Recruiter@123` *(CloudPeak Analytics)*

### Administrator Account
- Configured via `ADMIN_EMAIL` and `ADMIN_PASSWORD` in `.env` (see `.env.example` for local defaults before customizing). Never expose production admin credentials in public pages or repositories.

---

## 8. REST API Overview (`/api/v1/`)

- **Auth**: `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me`
- **Jobs**: `GET /api/v1/jobs`, `GET /api/v1/jobs/<id>`, `POST /api/v1/jobs`, `PUT/PATCH /api/v1/jobs/<id>`, `DELETE /api/v1/jobs/<id>`
- **Applications**: `POST /api/v1/jobs/<id>/apply`, `GET /api/v1/applications/my`, `GET /api/v1/applications/recruiter`, `GET /api/v1/applications/<id>`, `PATCH /api/v1/applications/<id>/status`
- **Profiles**: `GET /api/v1/profile`, `PUT/PATCH /api/v1/profile`
- **Admin**: `GET /api/v1/admin/stats`, `GET /api/v1/admin/users`, `PATCH /api/v1/admin/users/<id>/status`, `GET /api/v1/admin/jobs`, `PATCH /api/v1/admin/jobs/<id>/status`, `GET /api/v1/admin/applications`

---

## 9. Running Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## 10. Future Enhancements

- Email notifications via SMTP for interview invitations and status changes
- Skill synonym dictionary (e.g., `JS` <-> `JavaScript`) in `app/services/matching.py`
- Interview slot scheduling calendar between recruiters and shortlisted students
- Exportable placement reports (CSV/PDF) for campus administrators
