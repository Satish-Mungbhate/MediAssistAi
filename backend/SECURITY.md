# Security notes and deployment checklist

This is a security-oriented starter, not a certification or a substitute for a penetration test.

## Implemented in starter
- SQL injection: SQLAlchemy parameterized ORM queries; never build SQL from user input.
- XSS: React's normal escaping; avoid `dangerouslySetInnerHTML`; sanitize any rich HTML.
- CSRF: session JWT is HttpOnly cookie; mutating cookie-authenticated endpoints require `X-CSRF-Token` matching `ma_csrf` cookie.
- Uploads: size, extension, MIME and basic file-signature checks; uploads are not stored by this starter.
- SSRF: `validate_outbound_url` rejects non-HTTPS, credentials and non-public resolved IPs. Do not add arbitrary URL fetches without DNS rebinding protections and redirect revalidation.
- Broken object authorization: record access checks ownership on read/delete.
- Rate limits: SlowAPI on login/register/upload plus global limit. Configure trusted proxy handling in deployment.
- Passwords: Argon2 hashing.
- MFA: optional TOTP setup/confirm/login.
- Permissions: role assignment blocked from public registration; endpoints check user and role.
- JWT: short-lived, signed cookie; secret from environment; no token in localStorage.
- CORS: explicit origin allowlist; credentials enabled only for those origins.
- Webhook signature helper: HMAC SHA-256 constant-time compare; call it in each webhook handler.
- Production sourcemaps: Vite `sourcemap: false`.
- Secrets: `.env` excluded from git; use secret manager in production.
- Default credentials: no seeded admin/default password.
- Dependencies: lockfiles retained; audit commands below.

## Before production (required)
1. Generate a strong `JWT_SECRET` (`python -c "import secrets; print(secrets.token_urlsafe(48))"`), use HTTPS and set `COOKIE_SECURE=true`.
2. Set exact frontend origins and actual trusted hosts; replace `YOUR_API_DOMAIN`.
3. Use a dedicated PostgreSQL runtime role that does not own tables and lacks `BYPASSRLS`. Review and apply `migrations/001_row_level_security.sql` only after implementing transaction-local `app.current_user_id` and `app.is_admin` values for every transaction. RLS is not fully activated by application code until that integration is complete.
4. Add database migrations (Alembic), backups, monitoring, audit logging, password reset and account recovery.
5. Add malware scanning, sandboxed parsing, private object storage, and file retention/deletion policies before storing uploads.
6. Add login lockout/alerting, MFA recovery codes, and verify all webhook signatures at each webhook route.
7. Review role matrix for counsellor/district/state/national users. Do not grant broad access based only on a client-selected route.
8. Run `pip-audit` and `npm audit`; update and test vulnerable dependencies. Check licenses and pin reviewed versions.
9. Deploy behind TLS and a correctly configured reverse proxy; add security headers (CSP, HSTS, frame-ancestors, nosniff), logs without secrets/health notes, and incident response.
10. Run unit/integration tests and an authorized security assessment before handling real health data.

## Commands
- `pip install -r requirements.txt`
- `pip-audit`
- frontend: `npm audit`
