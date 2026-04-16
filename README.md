# MediCore — Hospital Management System

A full-stack hospital management system with role-based dashboards for administrators, doctors, patients, and receptionists. Built with Flask (REST API) and Vue 3 (SPA), backed by SQLite, Redis, and Celery for background jobs.

## Features

### Role-Based Access

- **Admin** — Manage doctors, patients, departments, and appointments. Dashboard with system-wide statistics. Download any system data (doctors, patients, appointments, complete export).
- **Doctor** — View appointments, record diagnoses and prescriptions, manage weekly availability slots, review patient history, download assigned patient data, and access monthly reports.
- **Patient** — Search doctors by department/specialization, book appointments, view treatment history, export records to CSV, manage profile, download own data.
- **Receptionist** — Register patients and manage appointment booking/triage using workload-aware doctor assignment.

### Role-Based Download Features

| Role | Endpoint | Description |
|------|----------|-------------|
| Doctor | `GET /api/doctor/reports/monthly` | List doctor monthly reports (PDF files) |
| Doctor | `GET /api/doctor/reports/monthly/<filename>` | Download own monthly report (PDF) |
| Doctor | `GET /api/doctor/patients/<id>/download` | Download assigned patient treatment/history data (CSV) |
| Admin | `GET /api/admin/reports/download/doctors` | Download all doctors data (CSV) |
| Admin | `GET /api/admin/reports/download/patients` | Download all patients data (CSV) |
| Admin | `GET /api/admin/reports/download/appointments` | Download all appointments (CSV) |
| Admin | `GET /api/admin/reports/download/all` | Download complete system export (CSV) |
| Patient | `GET /api/patient/data/download` | Download own complete data (CSV) |
| Patient | `POST /api/patient/export/treatment-history` | Async export treatment history (CSV via email) |

### Background Jobs (Celery)

- **Daily Reminders** — Email, Google Chat, and SMS notifications for patients with same-day appointments (7:00 AM IST).
- **Monthly Reports** — Auto-generated PDF reports per doctor with appointment summaries, treatment details, and diagnosis/medication breakdowns (1st of each month, 6:00 AM IST).
- **CSV Export** — Patients trigger an async export of their full treatment history. Progress is tracked in real-time via polling, and an email is sent on completion.
- **Ops Automation** — Periodic workload snapshots, forecast updates, and backup tasks for operational resilience.

### Security

- JWT authentication with role-based route guards
- Refresh-token session lifecycle with token rotation (`/api/auth/refresh`, `/api/auth/logout`, `/api/auth/logout-all`)
- Account hardening (failed login tracking, temporary lockout, token-version revocation)
- Backend authorization enforcement on all endpoints
- Append-only audit logging with hash-chain integrity verification
- Security events for auth failures and authorization denials
- IDOR protection on patient data access
- Redis caching with event-based invalidation
- CORS configuration for allowed origins

### Observability and Ops

- Health checks: `GET /api/health`, `GET /api/health/deep`
- Prometheus metrics endpoint: `GET /metrics`
- Backup/DR ops endpoints: trigger backup, restore, execute DR drill
- Async task telemetry stored in DB (`AsyncTaskEvent`)

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Vue 3, Vue Router 4, Axios, Vite 5 |
| Backend | Flask, Flask-JWT-Extended, SQLAlchemy, Flask-Migrate |
| Database | SQLite (default), supports PostgreSQL/MySQL via `DATABASE_URL` |
| Cache | Redis (DB 0) |
| Task Queue | Celery with Redis broker (DB 1) |
| PDF | xhtml2pdf |
| API Docs | Flasgger (Swagger 2.0) |

---

## Project Structure

```
hospital-management-system-V2/
├── run.py                    # Flask entry point
├── manage.py                 # Flask-Migrate CLI
├── seed_doctors.py           # Seed script (1 doctor per department)
├── requirements.txt
├── scripts/                  # Backup restore + DR drill scripts
├── tests/                    # Targeted tests (NLP, forecaster, DR drill)
├── api.yaml                  # Swagger spec
│
├── backend/
│   ├── __init__.py           # App factory (create_app)
│   ├── config.py             # All configuration
│   ├── extensions.py         # SQLAlchemy, JWT, Celery, Redis
│   ├── celery_worker.py      # Celery worker entry point
│   ├── api/
│   │   ├── __init__.py       # Blueprint registration
│   │   ├── auth/routes.py    # Login, register, refresh/logout, current user
│   │   ├── admin/routes.py   # CRUD doctors/patients/departments + downloads
│   │   ├── doctor/routes.py # Appointments, diagnosis, availability + downloads
│   │   ├── patient/routes.py # Dashboard, booking, profile + exports
│   │   ├── clinical/routes.py # Clinical summary generation + revisions
│   │   ├── forecast/routes.py # Forecast endpoints
│   │   ├── receptionist/routes.py # Receptionist dashboard + booking
│   │   ├── ops/routes.py      # Backup/restore/DR endpoints
│   │   └── public/routes.py  # Public endpoints (no auth)
│   ├── models/               # SQLAlchemy models
│   ├── tasks/                # Celery tasks (email, reminders, reports, export, ops telemetry)
│   └── utils/                # Cache, decorators, scheduler, security, NLP, forecasting
│
├── frontend/
│   ├── src/
│   │   ├── api/              # Axios instance + API modules
│   │   ├── components/       # Layout, auth forms, modals, dialogs
│   │   ├── composables/      # useDialog
│   │   ├── router/           # Vue Router with auth guards
│   │   └── views/            # Admin, Doctor, Patient dashboards
│   ├── vite.config.js        # Dev server (port 3000), proxy to Flask
│   └── dist/                 # Production build
│
├── migrations/               # Alembic migration versions
└── instance/                 # SQLite DB, seed outputs, exports, reports
```

---

## Getting Started

### Prerequisites

- Python 3.10+
- Node.js 18+
- Redis server running on localhost:6379

### Backend Setup

```bash
# Create and activate virtual environment
python -m venv hms
source hms/bin/activate   # Linux/macOS
# hms\Scripts\activate    # Windows

# Install dependencies
pip install -r requirements.txt

# Initialize the database
flask --app run:app db upgrade

# (Optional) Seed doctors — creates 20 doctors, one per department
python seed_doctors.py

# Start the Flask server
python run.py
```

The API will be available at `http://localhost:5000`. Swagger UI is at `http://localhost:5000/api/docs`.

A default admin account is created automatically on first run:
- **Username:** `admin`
- **Password:** `Admin@123` (override with `ADMIN_DEFAULT_PASSWORD` env var)

### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start dev server
npm run dev
```

The frontend will be available at `http://localhost:3000`. API requests are proxied to the Flask backend.

### Celery (Optional — for background jobs)

```bash
# Start the worker (processes tasks)
celery -A backend.celery_worker.celery worker --loglevel=info

# Start the beat scheduler (dispatches scheduled tasks)
celery -A backend.celery_worker.celery beat --loglevel=info
```

---

## API Overview

~55 endpoints across 9 blueprints. All endpoints except `/api/public/*` and `/api/auth/login|register` require a JWT Bearer token.

| Blueprint | Prefix | Auth | Description |
|-----------|--------|------|-------------|
| **auth** | `/api/auth` | No | Login, register, get current user |
| **public** | `/api/public` | No | List departments, specializations, doctors |
| **admin** | `/api/admin` | Admin | CRUD + downloads, dashboard, search |
| **doctor** | `/api/doctor` | Doctor | Appointments, diagnosis, availability, downloads |
| **patient** | `/api/patient` | Patient | Dashboard, booking, profile, exports |
| **clinical** | `/api/clinical` | Doctor/Admin | Clinical summary generate/revise |
| **forecast** | `/api/forecast` | Admin/Doctor/Receptionist | Workload and demand forecasting |
| **receptionist** | `/api/receptionist` | Receptionist/Admin | Patient registration and appointment management |
| **ops** | `/api/ops` | Admin | Backup trigger, restore, DR drill |

### Key Endpoints

#### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/login` | Login with username/password |
| POST | `/api/auth/register` | Register new user (admin-only) |
| POST | `/api/auth/refresh` | Rotate refresh token and issue new access token |
| POST | `/api/auth/logout` | Revoke current refresh session |
| POST | `/api/auth/logout-all` | Revoke all user sessions |
| GET | `/api/auth/me` | Get current user info |

#### Admin Audit
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/admin/audit/logs` | Paginated append-only audit log entries |
| GET | `/api/admin/audit/integrity-check` | Verify audit hash-chain integrity |

#### Admin Downloads
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/admin/reports/download/doctors` | Download all doctors as CSV |
| GET | `/api/admin/reports/download/patients` | Download all patients as CSV |
| GET | `/api/admin/reports/download/appointments` | Download all appointments as CSV |
| GET | `/api/admin/reports/download/all` | Download complete system export |
| POST | `/api/admin/reports/generate` | Trigger monthly report generation |

#### Doctor Downloads
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/doctor/reports/monthly` | List own monthly reports |
| GET | `/api/doctor/reports/monthly/<filename>` | Download own monthly report (PDF) |
| GET | `/api/doctor/patients/<id>/download` | Download assigned patient data (CSV) |

#### Patient Downloads
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/patient/data/download` | Download own complete data (CSV) |
| POST | `/api/patient/export/treatment-history` | Trigger async export (CSV via email) |
| GET | `/api/patient/export/status/<task_id>` | Poll export progress |
| GET | `/api/patient/export/download/<filename>` | Download completed export |

#### Clinical, Forecast, Receptionist, Ops
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/clinical/summary/generate` | Generate NLP clinical summary for appointment |
| PUT | `/api/clinical/summary/revise` | Revise generated clinical summary |
| GET | `/api/forecast` | Get workload and demand forecast |
| GET | `/api/receptionist/dashboard` | Receptionist operational dashboard |
| POST | `/api/receptionist/patients/register` | Register patient as receptionist |
| POST | `/api/receptionist/appointments/manage` | Create/manage appointments with workload-aware assignment |
| POST | `/api/ops/backup/trigger` | Trigger async backup task |
| POST | `/api/ops/restore` | Execute restore helper script |
| POST | `/api/ops/dr-drill/execute` | Trigger DR drill task |
| GET | `/api/health` | Basic liveness health check |
| GET | `/api/health/deep` | Deep health check (DB + Redis) |
| GET | `/metrics` | Prometheus metrics endpoint |

---

## Data Models

```
User ──────── Admin (1:1)
  │
  ├───────── Doctor (1:1) ──── Department (M:1)
  │              │
  │              └──── DoctorAvailability (1:M)
  │
  └───────── Patient (1:1)
                 │
                 └──── Appointment (1:M) ──── Doctor (M:1)
                            │
                            └──── Treatment (1:1)
                                      │
                                      └──── Medication (1:M)

User ──────── AuthSession (1:M)
User ──────── SecurityEvent (1:M)
User ──────── AuditLog (1:M)

Appointment ─ ClinicalSummary (1:1) ─ ClinicalSummaryRevision (1:M)
Doctor ────── WorkloadMetric (1:M)
ForecastHistory (hospital/doctor scopes)
AsyncTaskEvent (task lifecycle telemetry)
```

- All primary keys are UUID strings except `Medication.id` (integer autoincrement).
- Appointment statuses: `booked`, `completed`, `cancelled`, `rescheduled`.

---

## Environment Variables

All variables have sensible defaults and are optional for local development. Only `MAIL_USERNAME` and `MAIL_PASSWORD` are needed if you want email notifications to work.

| Variable | Default | Description |
|----------|---------|-------------|
| `SECRET_KEY` | Random | Flask secret key |
| `JWT_SECRET_KEY` | Random | JWT signing key |
| `JWT_ACCESS_TOKEN_EXPIRES_MINUTES` | `15` | Access token lifetime (minutes) |
| `REFRESH_TOKEN_EXPIRATION_DAYS` | `7` | Refresh session expiration (days) |
| `LOGIN_MAX_FAILED_ATTEMPTS` | `5` | Failed login threshold before lockout |
| `LOGIN_LOCKOUT_MINUTES` | `15` | Account lockout duration |
| `DATABASE_URL` | `sqlite:///hospital.db` | Database connection string |
| `REDIS_HOST` | `localhost` | Redis host |
| `REDIS_PORT` | `6379` | Redis port |
| `REDIS_DB` | `0` | Redis DB for cache |
| `CELERY_BROKER_URL` | `redis://localhost:6379/1` | Celery broker |
| `CELERY_RESULT_BACKEND` | `redis://localhost:6379/1` | Celery result store |
| `MAIL_SERVER` | `smtp.gmail.com` | SMTP server |
| `MAIL_PORT` | `587` | SMTP port |
| `MAIL_USE_TLS` | `true` | Use STARTTLS |
| `MAIL_USERNAME` | — | SMTP username |
| `MAIL_PASSWORD` | — | SMTP password |
| `MAIL_DEFAULT_SENDER` | `noreply@hospital.local` | From address |
| `GCHAT_WEBHOOK_URL` | — | Google Chat webhook URL |
| `SMS_ACCOUNT_SID` | — | Twilio account SID |
| `SMS_AUTH_TOKEN` | — | Twilio auth token |
| `SMS_FROM_NUMBER` | — | Twilio sender number |
| `EXPORT_DIR` | `instance/exports` | CSV export directory |
| `REPORT_DIR` | `instance/reports` | PDF report directory |
| `BACKUP_DIR` | `instance/backups` | Backup directory |
| `BACKUP_RETENTION_HOURS` | `48` | Local backup retention window |
| `S3_BACKUP_UPLOAD_ENABLED` | `false` | Enable S3 backup upload |
| `S3_BACKUP_BUCKET` | — | S3 bucket for backups |
| `S3_BACKUP_PREFIX` | `backups` | S3 object prefix |
| `S3_UPLOAD_MAX_ATTEMPTS` | `3` | S3 upload retry attempts |
| `ENABLE_TRANSFORMER_SUMMARIZATION` | `false` | Enable transformer summarization in NLP |
| `TRANSFORMER_MODEL_NAME` | `sshleifer/distilbart-cnn-12-6` | Transformer model name |
| `FORECAST_MODEL` | `baseline` | Forecast selection (`baseline`, `arima`, `lightgbm`, `auto`) |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:3000,http://localhost:5000` | Allowed CORS origins |
| `FLASK_DEBUG` | `false` | Enable debug mode |
| `ADMIN_DEFAULT_PASSWORD` | `Admin@123` | Default admin password |

---

## Production Build

```bash
# Build the frontend
cd frontend
npm run build

# The dist/ output is served by Flask's static file handler
# Run the Flask app in production with a WSGI server:
gunicorn -w 4 -b 0.0.0.0:5000 "backend:create_app()"
```

Set `SECRET_KEY` and `JWT_SECRET_KEY` to fixed values in production (the defaults regenerate on restart, which invalidates all sessions).

---

## License

This project is for educational purposes.
