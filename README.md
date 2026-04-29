# EduPulse — Academic Performance Intelligence Platform

A full-stack Django web application for academic result tracking, analytics, and reporting.  
**Final Year B.Tech CSE Project** — built exactly to the EduPulse synopsis specifications.

---

## Quick Start

```bash
# 1. Extract the ZIP and open a terminal inside the edupulse folder

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Mac / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up the database (already seeded in the ZIP)
python manage.py migrate

# 5. Start the server
python manage.py runserver

# 6. Open in browser
#    http://127.0.0.1:8000/
```

> The `db.sqlite3` file in the ZIP is pre-seeded with demo users and 60+ results. You can log in immediately.

---

## Login Credentials

| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `admin123` |
| Faculty | `prof_sharma` | `fac123` |
| Faculty | `prof_gupta` | `fac123` |
| HOD/Management | `hod_cse` | `hod123` |
| Students | `student01` – `student10` | `stu123` |

---

## What Each Role Can Do

### Admin (`/admin-panel/`)
- **Dashboard** — 5 Google Charts (Pie, Line, Bar, Column, Scatter) with live filters by batch, semester, subject, date
- **Leaderboard** — Top 20 students ranked by average marks with 🥇🥈🥉 medals
- **Users** — Full CRUD: create, view, edit (name/email/role/password), delete
- **Batches** — Full CRUD with subject count display
- **Subjects** — Full CRUD with faculty assignment per subject
- **Results** — Full CRUD: add single, bulk upload, edit (grade auto-recomputes), delete, bulk delete with checkboxes
- **CSV Upload** — Drag-and-drop, full row-by-row validation, preview before confirming
- **Template Downloads** — Pre-filled CSV and Excel (.xlsx) templates with real usernames/codes
- **Exports** — CSV (streaming), Excel with colour-coded grades + Summary sheet, PDF with ReportLab
- **Settings** — View email config, alert threshold, database info, quick action links
- **Django Admin** — `/admin/` with Profile inline, custom branding, date hierarchy

### Faculty (`/faculty/`)
- **Dashboard** — Pass/Fail pie + Grade distribution column chart, filterable by subject/semester
- **Subject Cards** — Clickable → drill into any subject's ranked student results list
- **CSV Export** — Download results scoped to their own subjects only

### HOD / Management (`/hod/`)
- **Dashboard** — All 4 charts, batch comparison table, filterable by batch/semester
- **Subject Drill-Down** — Click any subject → full ranked student list with pass-rate bar
- **Batch Filter** — Subjects table updates to show only selected batch's subjects

### Student (`/student/`)
- **My Results** — Detailed table with progress bars, grade badges, percentile rank, exam dates
- **CGPA Display** — Calculated on 10-point scale, with per-semester GPA breakdown
- **Best/Worst Subjects** — Highlighted cards showing top and weakest performance
- **Charts** — Grade breakdown pie + semester trend line chart
- **Print Result Slip** — `/result-slip/` — printable, semester-filterable, print-optimised CSS

### All Roles
- **My Profile** — Edit name, email, phone, department + change password (session preserved)

---

## CSV / Excel Upload Format

```
username,subject_code,marks_obtained,max_marks,exam_date
student01,CS301,78,100,2024-11-15
student02,CS301,45,100,2024-11-15
```

| Column | Required | Notes |
|---|---|---|
| username | Yes | Must match an existing Student account |
| subject_code | Yes | Must match an existing Subject code |
| marks_obtained | Yes | 0 ≤ marks ≤ max_marks |
| max_marks | No | Defaults to 100 |
| exam_date | Yes | YYYY-MM-DD, DD/MM/YYYY, or MM/DD/YYYY |

Download a pre-filled template from the Upload page (CSV or Excel).

---

## Grade Scale

| Percentage | Grade |
|---|---|
| ≥ 90% | O — Outstanding |
| 80–89% | A+ — Excellent |
| 70–79% | A — Very Good |
| 60–69% | B+ — Good |
| 50–59% | B — Above Average |
| 40–49% | C — Satisfactory |
| < 40% | F — Fail |

Grades are **auto-computed on every save** — never entered manually.

---

## CGPA / GPA Calculation

Each subject's percentage is divided by 10 to get its GPA contribution (10-point scale).  
Semester GPA = average of all subject GPAs in that semester.  
CGPA = average of all semester GPAs.

---

## Email Alerts

When a student's marks fall below the threshold (default: 40%), the system automatically:
1. Emails the student
2. Emails their faculty

In development mode, emails print to the terminal. Switch to real SMTP by editing `settings.py`:

```python
EMAIL_BACKEND     = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST        = 'smtp.gmail.com'
EMAIL_PORT        = 587
EMAIL_USE_TLS     = True
EMAIL_HOST_USER   = 'your@gmail.com'
EMAIL_HOST_PASSWORD = 'your-app-password'   # Google Account → Security → App Passwords
```

---

## Management Commands

```bash
# Seed demo users and results (idempotent — safe to run multiple times)
python manage.py seed_demo

# Full database reset + re-seed (prompts for confirmation)
python manage.py reset_db

# Skip confirmation prompt
python manage.py reset_db --yes

# Run the full test suite (129 tests)
python manage.py test core -v 2
```

---

## Project Structure

```
edupulse/
├── edupulse/
│   ├── settings.py          # All config: DB, email, threshold, static
│   ├── urls.py              # Root URL conf + handler403/404
│   ├── wsgi.py / asgi.py
│
├── core/
│   ├── models.py            # 5 tables: Profile, Batch, Subject, Result + User
│   ├── decorators.py        # @admin_required, @faculty_required, @hod_required, @student_required
│   ├── signals.py           # post_save on Result → email alert if marks < threshold
│   ├── admin.py             # Django admin: Profile inline, custom branding, date hierarchy
│   ├── apps.py              # Connects signals on startup
│   ├── urls.py              # 48 URL routes
│   ├── tests.py             # 129 test methods across 22 test classes
│   │
│   ├── views/
│   │   ├── __init__.py      # Exports all view functions
│   │   ├── auth_views.py    # login, logout, dashboard_router, error_403, error_404
│   │   ├── shared_views.py  # my_profile, result_slip (all roles)
│   │   ├── admin_views.py   # All admin features (~30 functions)
│   │   ├── faculty_views.py # faculty_dashboard, subject_detail, export_csv
│   │   ├── hod_views.py     # hod_dashboard, hod_subject_detail
│   │   ├── student_views.py # student_dashboard (percentile, CGPA)
│   │   └── chart_api.py     # 8 JSON endpoints for Google Charts
│   │
│   ├── templates/
│   │   ├── 403.html / 404.html
│   │   ├── core/            # base.html (sidebar+topbar), login.html, profile.html
│   │   ├── admin_panel/     # 14 templates (dashboard, CRUD, upload, export, leaderboard)
│   │   ├── faculty/         # dashboard.html, subject_detail.html
│   │   ├── hod/             # dashboard.html, subject_detail.html
│   │   └── student/         # dashboard.html (CGPA, percentile), result_slip.html
│   │
│   ├── templatetags/
│   │   └── edupulse_tags.py # get_item filter, grade_badge_color filter
│   │
│   ├── static/
│   │   ├── css/edupulse.css # Custom styles: hover lift, print, upload zone, alerts
│   │   └── js/edupulse.js   # Auto-dismiss alerts, drag-drop, active nav highlight
│   │
│   └── management/commands/
│       ├── seed_demo.py     # python manage.py seed_demo
│       └── reset_db.py      # python manage.py reset_db [--yes]
│
├── db.sqlite3               # Pre-seeded SQLite database
├── manage.py
├── requirements.txt         # Django, openpyxl, reportlab
├── setup_demo.py            # Alternative seeder (plain Python script)
└── sample_results.csv       # Example upload file
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11+, Django 4.x (MVT architecture) |
| Database | SQLite3 (zero-config, Django built-in) |
| ORM | Django ORM — annotate, Count, Avg, Q objects |
| Frontend | HTML5, Bootstrap 5, Vanilla JavaScript (ES6+) |
| Charts | Google Charts API — Pie, Line, Bar, Column, Scatter |
| Excel Import | openpyxl |
| Excel Export | openpyxl (colour-coded, Summary sheet) |
| PDF Export | ReportLab |
| Email | Django SMTP (console backend in dev) |
| Auth | Django contrib.auth + custom Profile model |
| RBAC | Custom decorators (@admin_required, etc.) |
| Tests | Django TestCase — 129 methods, 22 classes |

---

## References

1. Django Documentation — https://docs.djangoproject.com/
2. Google Charts — https://developers.google.com/chart
3. Bootstrap 5 — https://getbootstrap.com/docs/5.0/
4. Python 3.11 Docs — https://docs.python.org/3/
5. openpyxl — https://openpyxl.readthedocs.io/
6. ReportLab — https://www.reportlab.com/docs/
7. Mozilla Fetch API — https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API
