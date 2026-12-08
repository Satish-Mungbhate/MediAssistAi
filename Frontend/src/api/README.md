# Frontend API integration
Existing UI files are intentionally preserved. Use `authApi` from `client.js` in Login/Register forms:
- `await authApi.login({ email, password, otp })`
- `await authApi.register({ full_name, email, password })`
- `await authApi.me()` and `await authApi.logout()`
Sessions are HttpOnly cookies, not localStorage. Never save access tokens in localStorage/sessionStorage.
Set `VITE_API_BASE_URL` in `.env.local` when API is not at localhost:8000.
