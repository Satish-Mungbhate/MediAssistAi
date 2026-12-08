import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { authApi } from "../api/client";

const roleRoutes = {
  victim: "/victim-dashboard",
  counsellor: "/counsellor-dashboard",
  district: "/district-dashboard",
  state: "/state-dashboard",
  national: "/national-dashboard",
  national_admin: "/national-dashboard",
  admin: "/national-dashboard",
};

function Login() {
  const navigate = useNavigate();
  const [role, setRole] = useState("victim");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [otp, setOtp] = useState("");
  const [errors, setErrors] = useState({});
  const [formAlert, setFormAlert] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleLogin(e) {
    e.preventDefault();
    const nextErrors = {};
    if (!/^\S+@\S+\.\S+$/.test(email.trim())) nextErrors.email = "Enter a valid email address.";
    if (!password) nextErrors.password = "Enter your password.";
    if (Object.keys(nextErrors).length) {
      setErrors(nextErrors); setFormAlert("Please correct the highlighted fields."); return;
    }
    setErrors({}); setFormAlert(""); setBusy(true);
    try {
      const result = await authApi.login({ email: email.trim().toLowerCase(), password, ...(otp ? { otp } : {}) });
      const user = result.user;
      const expected = role === "national" ? ["national", "national_admin", "admin"] : [role];
      if (!expected.includes(user.role)) {
        await authApi.logout().catch(() => {});
        setFormAlert(`This account is registered as ${user.role}. Select the matching account type or contact your administrator.`);
        return;
      }
      navigate(roleRoutes[user.role] || "/", { replace: true });
    } catch (error) {
      setFormAlert(error.message || "Login failed. Please try again.");
    } finally { setBusy(false); }
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-logo"><i className="fa-solid fa-brain"></i><h1>MediAssistAI</h1><p>Mental Health Monitoring Platform</p></div>
        <h2>Login</h2>
        <div className="role-options">
          {[ ["victim", "Victim"], ["counsellor", "Counsellor"], ["district", "District"], ["state", "State"], ["national", "National"] ].map(([value, label]) => (
            <button key={value} type="button" className={`role-option ${role === value ? "active" : ""}`} onClick={() => setRole(value)}>{label}</button>
          ))}
        </div>
        <form onSubmit={handleLogin} noValidate>
          {formAlert && <p className="form-alert" role="alert">{formAlert}</p>}
          <div className="form-group"><label htmlFor="login-email">Email Address</label><input id="login-email" type="email" autoComplete="username" placeholder="Enter your email address" value={email} onChange={(e) => setEmail(e.target.value)} aria-invalid={Boolean(errors.email)} />{errors.email && <small className="form-error" role="alert">{errors.email}</small>}</div>
          <div className="form-group"><label htmlFor="login-password">Password</label><input id="login-password" type="password" autoComplete="current-password" placeholder="Enter password" value={password} onChange={(e) => setPassword(e.target.value)} aria-invalid={Boolean(errors.password)} />{errors.password && <small className="form-error" role="alert">{errors.password}</small>}</div>
          <div className="form-group"><label htmlFor="login-otp">Authenticator code (if MFA is enabled)</label><input id="login-otp" inputMode="numeric" autoComplete="one-time-code" maxLength={8} placeholder="6-digit code" value={otp} onChange={(e) => setOtp(e.target.value.replace(/\D/g, "").slice(0, 8))} /></div>
          <button className="auth-btn" type="submit" disabled={busy}>{busy ? "Signing in..." : "Login"}</button>
        </form>
        <div className="auth-bottom">Don't have an account? <Link to="/register">Register</Link></div>
        <Link to="/" className="back-home">← Back to Home</Link>
      </div>
    </div>
  );
}
export default Login;
