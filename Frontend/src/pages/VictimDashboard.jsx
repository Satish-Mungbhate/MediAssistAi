import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { apiRequest, authApi } from "../api/client";

function VictimDashboard() {
  const navigate = useNavigate();
  const [checkin, setCheckin] = useState("");
  const [mood, setMood] = useState("");
  const [history, setHistory] = useState([]);
  const [summary, setSummary] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  async function load() {
    try {
      const [items, stats] = await Promise.all([apiRequest("/api/check-ins"), apiRequest("/api/dashboard/summary")]);
      setHistory(items); setSummary(stats); setError("");
    } catch (e) { setError(e.message || "Unable to load your check-in history."); }
  }
  useEffect(() => { load(); }, []);

  async function analyzeCheckin(e) {
    e.preventDefault();
    if (!checkin.trim()) { setError("Please describe how you are feeling."); return; }
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await apiRequest("/api/check-ins", { method: "POST", body: JSON.stringify({ message: checkin.trim(), mood: mood || null, language: "English" }) });
      setCheckin(""); setMood("");
      setNotice(result.analysis?.needs_human_review ? "Your check-in was saved. The prototype suggests a human review; this is not a diagnosis." : "Your check-in was saved successfully. The automated result is only a basic text estimate.");
      await load();
    } catch (e) { setError(e.message || "Could not save your check-in."); }
    finally { setBusy(false); }
  }
  async function logout() { try { await authApi.logout(); } catch { /* session may have expired */ } navigate("/login", { replace: true }); }

  const latest = history[0];
  return <div className="dashboard-page">
    <aside className="sidebar"><div className="sidebar-logo"><i className="fa-solid fa-brain"></i><span>MediAssistAI</span></div><ul className="sidebar-menu"><li><a href="#dashboard" className="active"><i className="fa-solid fa-house"></i><span>Dashboard</span></a></li><li><a href="#checkin"><i className="fa-solid fa-comment"></i><span>Check-in</span></a></li><li><a href="#history"><i className="fa-solid fa-clock-rotate-left"></i><span>History</span></a></li><li><a href="#support"><i className="fa-solid fa-headset"></i><span>Support</span></a></li><li><Link to="/login" onClick={(e) => { e.preventDefault(); logout(); }}><i className="fa-solid fa-right-from-bracket"></i><span>Logout</span></Link></li></ul></aside>
    <main className="dashboard-main"><div className="dashboard-header"><div><h1>Welcome to MediAssistAI</h1><p>Your mental well-being monitoring dashboard</p></div><div className="profile-icon"><i className="fa-solid fa-user"></i></div></div>
      {error && <p className="form-alert" role="alert">{error}</p>}{notice && <p className="form-success" role="status">{notice}</p>}
      <div className="dashboard-grid"><div className="dashboard-card"><div className="card-top"><div><p>Total Check-ins</p><h3>{summary?.total_checkins ?? "—"}</h3></div><div className="card-icon"><i className="fa-solid fa-heart-pulse"></i></div></div><strong className="score-value">Personal history</strong></div>
        <div className="dashboard-card"><div className="card-top"><div><p>Last Check-in</p><h3>{latest ? new Date(latest.created_at).toLocaleDateString() : "None yet"}</h3></div><div className="card-icon"><i className="fa-solid fa-calendar-check"></i></div></div><p>{latest ? new Date(latest.created_at).toLocaleTimeString() : "Start with your first check-in"}</p></div>
        <div className="dashboard-card"><div className="card-top"><div><p>Monitoring Status</p><h3>Available</h3></div><div className="card-icon"><i className="fa-solid fa-shield-heart"></i></div></div><p>Submit a check-in when you choose.</p></div>
        <div className="dashboard-card"><div className="card-top"><div><p>Human Review</p><h3>{history.filter((r) => r.analysis?.needs_human_review).length}</h3></div><div className="card-icon"><i className="fa-solid fa-user-doctor"></i></div></div><p>Based on prototype review flags</p></div></div>
      <section className="dashboard-section" id="checkin"><div className="section-title"><div><h2>Daily Well-being Check-in</h2><p>Tell us how you are feeling today.</p></div></div>
        <form onSubmit={analyzeCheckin}><div className="form-group"><label htmlFor="mood-select">Optional mood</label><select id="mood-select" value={mood} onChange={(e) => setMood(e.target.value)}><option value="">Prefer not to say</option><option>Calm</option><option>Okay</option><option>Stressed</option><option>Sad</option><option>Anxious</option><option>Overwhelmed</option></select></div><textarea className="checkin-textarea" maxLength={5000} placeholder="Describe your feelings, concerns or experiences..." value={checkin} onChange={(e) => setCheckin(e.target.value)} />
          <button className="dashboard-btn" type="submit" disabled={busy}><i className="fa-solid fa-wand-magic-sparkles"></i>{busy ? "Saving..." : "Save and Analyze Check-in"}</button></form>
        <div className="dashboard-warning"><i className="fa-solid fa-circle-info"></i>This prototype uses simple English keyword rules, not a validated AI or clinical assessment. It cannot determine whether you are safe.</div>
      </section>
      <section className="dashboard-section" id="history"><div className="section-title"><h2>Recent Monitoring History</h2></div>
        {history.length === 0 ? <p>No check-ins yet. Your saved check-ins will appear here.</p> : <div className="history-list">{history.map((row) => <div className="history-row" key={row.id}><strong>{new Date(row.created_at).toLocaleString()}</strong><span>{row.analysis ? `Text estimate: ${row.analysis.distress_score ?? "not assessed"}` : "Analysis pending"}</span><span className={`history-status ${row.analysis?.needs_human_review ? "status-medium" : "status-low"}`}>{row.analysis?.review_level?.replaceAll("_", " ") || "Saved"}</span></div>)}</div>}
      </section>
      <section className="dashboard-section" id="support"><div className="system-alert"><i className="fa-solid fa-headset"></i><div><h3>Need Support?</h3><p>If you may be in immediate danger, contact local emergency services or a trusted person now. This application is not an emergency service and is not continuously monitored.</p></div></div></section>
    </main>
  </div>;
}
export default VictimDashboard;
