# MediAssistAI — Windows setup guide

This package keeps the existing MediAssistAI React visual style and adds working API integration, PostgreSQL persistence, session protection, check-in history, a review queue, audit records, and staff account provisioning. It is a development/prototype package, **not a clinically validated mental-health product or a production-ready deployment**.

## 1. What you need

Install:
- Docker Desktop (with Docker Compose enabled)
- Python 3.11
- Node.js compatible with the Vite version in `Frontend/package.json`
- VS Code (optional but recommended)

Open PowerShell. Extract this folder somewhere simple, for example `C:\Projects\MediAssistAI`.

## 2. One-time setup (recommended)

Open PowerShell in the extracted `MediAssistAI` folder and run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\setup-windows.ps1
```

The script:
1. Creates local `.env` files only if they do not already exist.
2. Generates a random local database password and JWT signing secret.
3. Creates the Python virtual environment and installs backend dependencies.
4. Installs frontend dependencies using the lockfile.
5. Starts PostgreSQL in Docker and waits for its health check.
6. Creates all database tables defined by the backend models.

The script does not overwrite existing `.env` files. Do not share `.env` files; they contain local secrets.

## 3. Start the backend

Open Terminal 1 in VS Code:

```powershell
cd C:\Projects\MediAssistAI\backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Check:
- Health: `http://localhost:8000/api/health`
- API documentation: `http://localhost:8000/docs`

The health endpoint should report both API and database status as `ok` / `connected`.

## 4. Start the frontend

Open Terminal 2:

```powershell
cd C:\Projects\MediAssistAI\Frontend
npm run dev -- --host localhost
```

Open the exact URL Vite prints, normally `http://localhost:5173`.

Use `localhost` consistently for both frontend and API in development. Mixing `localhost` and `127.0.0.1` can cause cookie behavior to be confusing.

## 5. Create a normal user

1. Open `http://localhost:5173/register`.
2. Enter full name, email, Indian mobile number, a password of 12–128 characters, preferred language, and consent.
3. Registration creates a **victim** account only and starts a session.
4. The dashboard lets you save a check-in and view saved history.

There is intentionally no public staff/admin registration and no default admin account.

## 6. Create a staff account

Stop neither server; open another PowerShell terminal:

```powershell
cd C:\Projects\MediAssistAI\backend
.\.venv\Scripts\Activate.ps1
python -m app.create_user --name "Support Staff" --email staff@example.com --role counsellor
```

The script prompts for the password securely. Supported staff roles: `counsellor`, `district`, `state`, `national`, `national_admin`, `admin`.

Log out of the victim account, then sign in with the staff email/password and choose the matching account type on the login screen. Staff credentials must be provisioned by an administrator using the command above. Treat this command as privileged.

## 7. Database tables

The backend model creates these PostgreSQL tables:

- `users` — accounts, roles, password hashes, consent state, MFA fields
- `health_records` — user-owned records
- `check_ins` — submitted check-in text and timestamps
- `analysis_results` — versioned baseline analysis output
- `alerts` — review queue items and their state
- `interventions` — counsellor follow-up records
- `notifications` — in-app notifications
- `consent_records` — consent version and timestamp history
- `audit_logs` — security-sensitive application events

For a fresh local database, `Base.metadata.create_all` creates missing tables in development. If upgrading an older database, **back it up first**, then review and apply `backend/migrations/002_expand_schema.sql` using your database administrator. `create_all` does not alter existing tables. The older row-level-security migration is not automatically applied; do not enable it until the application transaction context and least-privilege DB role are configured and tested.

## 8. Run checks

Backend terminal (or another backend virtual-environment terminal):

```powershell
python -m compileall app
python -m pytest -q
```

Frontend terminal:

```powershell
npm run lint
npm run build
```

Some dependency audit/build commands require internet access. Fix errors before sharing or deploying.

## 9. Troubleshooting

### PostgreSQL won't start

```powershell
docker compose ps
docker compose logs db
```

Check port `5432` is not used by another PostgreSQL installation. If the database volume already exists, changing `POSTGRES_PASSWORD` in `.env` does not automatically change the password stored inside that existing database.

### Backend says `DATABASE_URL` or `JWT_SECRET` is missing

Check `backend/.env` exists and contains those variables. Run Uvicorn from the `backend` directory so the settings loader finds that `.env` file.

### Browser shows CORS or cookie errors

Use the same host name consistently (`localhost`), confirm `Frontend/.env.local` contains `VITE_API_BASE_URL=http://localhost:8000`, confirm `FRONTEND_ORIGINS=http://localhost:5173` in `backend/.env`, and restart Vite/backend after changing env files.

### Registration says duplicate email/mobile

Use a different email and mobile, or inspect the existing account in the local database. Do not delete the database volume to solve a duplicate account.

### Old database does not have new columns

`create_all` does not alter existing tables. Back up the database, review `backend/migrations/002_expand_schema.sql`, and apply it to the existing database.

## 10. Important limitations and safety notes

- The included analysis is a transparent English keyword baseline for a software prototype, **not a trained AI model, clinically validated risk score, or diagnosis**. Hindi and Marathi analysis is not implemented; those submissions are flagged as not assessed and for human review.
- Alerts are a software workflow, not a continuously monitored emergency service. Do not use this prototype to make clinical or emergency decisions.
- Uploads are validated but not persisted. Private object storage and malware scanning must be implemented before enabling storage.
- Staff dashboard totals are live database counts, but geographic/organizational scopes are not fully modeled. Do not use it with real multi-region personal data until region assignment and row-level permissions are implemented and tested.
- The database schema is created for development. Production requires reviewed migrations, HTTPS, secure cookies, secret management, backups/restore tests, monitoring, privacy review, security testing, and legal/compliance review.
- No original `.env` secrets or prebuilt `node_modules`/Python virtual environment are packaged. The setup script creates local configuration and fresh dependencies.
