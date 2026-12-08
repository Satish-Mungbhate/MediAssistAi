$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host "=== MediAssistAI local setup ===" -ForegroundColor Cyan
foreach ($cmd in @("docker", "node", "npm", "py")) {
  if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
    throw "Missing prerequisite '$cmd'. Install Docker Desktop, Node.js, and Python 3.11+, then rerun this script."
  }
}

if (-not (Test-Path (Join-Path $Root ".env"))) {
  $DbPassword = (& py -c "import secrets; print(secrets.token_hex(24))").Trim()
  Set-Content -Path (Join-Path $Root ".env") -Value "POSTGRES_PASSWORD=$DbPassword`n" -Encoding ascii
  Write-Host "Created root .env with a random local PostgreSQL password."
}
$DbPassword = ((Get-Content (Join-Path $Root ".env") | Where-Object { $_ -match '^POSTGRES_PASSWORD=' } | Select-Object -First 1) -replace '^POSTGRES_PASSWORD=', '').Trim()
if (-not $DbPassword) { throw "POSTGRES_PASSWORD is missing from the root .env file." }

if (-not (Test-Path (Join-Path $Root "backend\.env"))) {
  $JwtSecret = (& py -c "import secrets; print(secrets.token_urlsafe(48))").Trim()
  @"
APP_ENV=development
DATABASE_URL=postgresql+psycopg://mediassist_app:$DbPassword@localhost:5432/mediassist
JWT_SECRET=$JwtSecret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_MINUTES=15
FRONTEND_ORIGINS=http://localhost:5173
COOKIE_SECURE=false
MAX_UPLOAD_MB=5
TRUSTED_HOSTS=["localhost","127.0.0.1"]
"@ | Set-Content -Path (Join-Path $Root "backend\.env") -Encoding ascii
  Write-Host "Created backend/.env with a fresh JWT secret."
}

if (-not (Test-Path (Join-Path $Root "Frontend\.env.local"))) {
  Set-Content -Path (Join-Path $Root "Frontend\.env.local") -Value "VITE_API_BASE_URL=http://localhost:8000`n" -Encoding ascii
  Write-Host "Created Frontend/.env.local."
}

if (-not (Test-Path (Join-Path $Root "backend\.venv\Scripts\python.exe"))) {
  py -3.11 -m venv (Join-Path $Root "backend\.venv")
}
$Python = Join-Path $Root "backend\.venv\Scripts\python.exe"
& $Python -m pip install --upgrade pip
& $Python -m pip install -r (Join-Path $Root "backend\requirements.txt")

Set-Location (Join-Path $Root "Frontend")
npm ci
Set-Location $Root

docker compose up -d db
Write-Host "Waiting for PostgreSQL health check..."
$Ready = $false
for ($i = 0; $i -lt 30; $i++) {
  $DbContainer = (docker compose ps -q db).Trim()
  if ($DbContainer) {
    $Health = (docker inspect --format "{{.State.Health.Status}}" $DbContainer 2>$null).Trim()
    if ($Health -eq "healthy") { $Ready = $true; break }
  }
  Start-Sleep -Seconds 2
}
if (-not $Ready) { docker compose ps; docker compose logs db; throw "PostgreSQL did not become healthy. See logs above." }
Set-Location (Join-Path $Root "backend")
& $Python init_db.py
Set-Location $Root
Write-Host "`nSetup complete. Start the backend and frontend in two terminals as shown in SETUP-GUIDE.md." -ForegroundColor Green
