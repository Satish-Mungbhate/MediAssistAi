import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { authApi } from "../api/client";
import { isValidIndianMobile, isValidPersonName } from "../utils/authValidation";

function Register() {
  const navigate = useNavigate();
  const [formData, setFormData] = useState({ name: "", email: "", mobile: "", password: "", language: "English", consent: false });
  const [errors, setErrors] = useState({});
  const [formAlert, setFormAlert] = useState("");
  const [busy, setBusy] = useState(false);

  const validateField = (name, value) => {
    if (name === "name" && (!value.trim() || !isValidPersonName(value))) return "Enter a valid full name.";
    if (name === "email" && !/^\S+@\S+\.\S+$/.test(value.trim())) return "Enter a valid email address.";
    if (name === "mobile" && !isValidIndianMobile(value)) return "Enter a valid 10-digit Indian mobile number.";
    if (name === "password" && (value.length < 12 || value.length > 128)) return "Password must contain 12–128 characters.";
    if (name === "language" && !["English", "Hindi", "Marathi"].includes(value)) return "Choose a supported language.";
    if (name === "consent" && !value) return "Consent is required to create an account.";
    return "";
  };

  const validateForm = (values) => Object.fromEntries(Object.keys(values).map((key) => [key, validateField(key, values[key])]));
  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    const fieldValue = type === "checkbox" ? checked : name === "mobile" ? value.replace(/\D/g, "").slice(0, 10) : value;
    setFormData((current) => ({ ...current, [name]: fieldValue }));
    setErrors((current) => ({ ...current, [name]: validateField(name, fieldValue) }));
  };

  async function handleSubmit(e) {
    e.preventDefault();
    const nextErrors = validateForm(formData);
    if (Object.values(nextErrors).some(Boolean)) { setErrors(nextErrors); setFormAlert("Please correct the highlighted fields before creating your account."); return; }
    setErrors({}); setFormAlert(""); setBusy(true);
    try {
      await authApi.register({ full_name: formData.name.trim(), email: formData.email.trim().toLowerCase(), mobile: formData.mobile, password: formData.password, preferred_language: formData.language, consent: formData.consent });
      setFormAlert("Account created successfully. Opening your dashboard...");
      navigate("/victim-dashboard", { replace: true });
    } catch (error) { setFormAlert(error.message || "Registration failed. Please try again."); }
    finally { setBusy(false); }
  }

  return (
    <div className="auth-page"><div className="auth-card register-card">
      <div className="auth-logo"><i className="fa-solid fa-brain"></i><h1>MediAssistAI</h1><p>Victim Registration</p></div>
      <h2>Create Account</h2>
      <form onSubmit={handleSubmit} noValidate>
        {formAlert && <p className="form-alert" role="status">{formAlert}</p>}
        <div className="form-group"><label htmlFor="register-name">Full Name</label><input id="register-name" type="text" name="name" autoComplete="name" maxLength={120} placeholder="Enter your name" value={formData.name} onChange={handleChange} aria-invalid={Boolean(errors.name)} />{errors.name && <small className="form-error" role="alert">{errors.name}</small>}</div>
        <div className="form-group"><label htmlFor="register-email">Email Address</label><input id="register-email" type="email" name="email" autoComplete="email" placeholder="Enter your email address" value={formData.email} onChange={handleChange} aria-invalid={Boolean(errors.email)} />{errors.email && <small className="form-error" role="alert">{errors.email}</small>}</div>
        <div className="form-group"><label htmlFor="register-mobile">Mobile Number</label><input id="register-mobile" type="tel" name="mobile" inputMode="numeric" autoComplete="tel" maxLength={10} placeholder="Enter 10-digit mobile number" value={formData.mobile} onChange={handleChange} aria-invalid={Boolean(errors.mobile)} />{errors.mobile && <small className="form-error" role="alert">{errors.mobile}</small>}</div>
        <div className="form-group"><label htmlFor="register-password">Password (12–128 characters)</label><input id="register-password" type="password" name="password" autoComplete="new-password" minLength={12} maxLength={128} placeholder="Create a strong password" value={formData.password} onChange={handleChange} aria-invalid={Boolean(errors.password)} />{errors.password && <small className="form-error" role="alert">{errors.password}</small>}</div>
        <div className="form-group"><label htmlFor="register-language">Preferred Language</label><select id="register-language" name="language" value={formData.language} onChange={handleChange}><option>English</option><option>Hindi</option><option>Marathi</option></select>{errors.language && <small className="form-error" role="alert">{errors.language}</small>}</div>
        <div className="consent-box"><input type="checkbox" id="register-consent" name="consent" checked={formData.consent} onChange={handleChange} aria-invalid={Boolean(errors.consent)} /><label htmlFor="register-consent">I consent to periodic interactions and AI-assisted monitoring. I understand this is not a clinical diagnosis.</label></div>
        {errors.consent && <small className="form-error" role="alert">{errors.consent}</small>}
        <button type="submit" className="auth-btn" disabled={busy}>{busy ? "Creating account..." : "Create Account"}</button>
      </form>
      <div className="auth-bottom">Already have an account? <Link to="/login">Login</Link></div>
      <Link to="/" className="back-home">← Back to Home</Link>
    </div></div>
  );
}
export default Register;
