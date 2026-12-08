import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { apiRequest, authApi } from "../api/client";

export default function StaffDashboard({ title, subtitle }) {
  const navigate = useNavigate();
  const [summary, setSummary] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [interventions, setInterventions] = useState([]);
  const [error, setError] = useState("");
  const [busyAlert, setBusyAlert] = useState(null);
  const [interventionForm, setInterventionForm] = useState({ alert_id: "", action_type: "Follow-up scheduled", notes: "" });
  const [interventionMessage, setInterventionMessage] = useState("");

  async function load() {
    try {
      const [stats, alertRows, interventionRows] = await Promise.all([
        apiRequest("/api/dashboard/summary"),
        apiRequest("/api/alerts"),
        apiRequest("/api/interventions").catch(() => []),
      ]);
      setSummary(stats); setAlerts(alertRows); setInterventions(interventionRows); setError("");
    } catch (e) { setError(e.message || "Could not load dashboard data."); }
  }
  useEffect(() => { load(); }, []);

  async function logout() {
    try { await authApi.logout(); } catch { /* redirect even if session expired */ }
    navigate("/login", { replace: true });
  }
  async function saveIntervention(event) {
    event.preventDefault(); setInterventionMessage("");
    if (!interventionForm.alert_id) { setInterventionMessage("Enter an alert ID first."); return; }
    try {
      await apiRequest("/api/interventions", { method: "POST", body: JSON.stringify({ alert_id: Number(interventionForm.alert_id), action_type: interventionForm.action_type, notes: interventionForm.notes }) });
      setInterventionMessage("Intervention saved.");
      setInterventionForm({ alert_id: "", action_type: "Follow-up scheduled", notes: "" });
      await load();
    } catch (e) { setInterventionMessage(e.message || "Could not save intervention."); }
  }

  async function updateAlert(id, status) {
    setBusyAlert(id);
    try { await apiRequest(`/api/alerts/${id}`, { method: "PATCH", body: JSON.stringify({ status }) }); await load(); }
    catch (e) { setError(e.message || "Could not update alert."); }
    finally { setBusyAlert(null); }
  }

  return <div className="dashboard-page">
    <aside className="sidebar"><div className="sidebar-logo"><i className="fa-solid fa-brain"></i><span>MediAssistAI</span></div>
      <ul className="sidebar-menu"><li><a href="#dashboard" className="active"><i className="fa-solid fa-house"></i><span>Dashboard</span></a></li><li><a href="#alerts"><i className="fa-solid fa-bell"></i><span>Alerts</span></a></li><li><a href="#interventions"><i className="fa-solid fa-user-doctor"></i><span>Interventions</span></a></li><li><Link to="/" onClick={(e) => { e.preventDefault(); logout(); }}><i className="fa-solid fa-right-from-bracket"></i><span>Logout</span></Link></li></ul>
    </aside>
    <main className="dashboard-main"><div className="dashboard-header"><div><h1>{title}</h1><p>{subtitle}</p></div><div className="profile-icon"><i className="fa-solid fa-user-doctor"></i></div></div>
      {error && <p className="form-alert" role="alert">{error}</p>}
      <div className="dashboard-grid">
        <div className="dashboard-card"><p>Registered Users</p><h3>{summary?.total_users ?? "—"}</h3></div>
        <div className="dashboard-card"><p>Total Check-ins</p><h3>{summary?.total_checkins ?? "—"}</h3></div>
        <div className="dashboard-card"><p>Open Alerts</p><h3 className="danger-number">{summary?.open_alerts ?? "—"}</h3></div>
        <div className="dashboard-card"><p>Interventions</p><h3>{summary?.interventions ?? "—"}</h3></div>
      </div>
      <section className="dashboard-section" id="alerts"><div className="section-title"><h2>Review Queue</h2></div>
        {alerts.length === 0 ? <p>No alerts are currently visible to your account.</p> : <div className="alert-list">{alerts.map((a) => <div className={`alert-card ${a.severity === "urgent_human_review" ? "high" : "medium"}`} key={a.id}><div className="alert-icon"><i className="fa-solid fa-circle-exclamation"></i></div><div className="alert-content"><span className="alert-label">{a.severity.replaceAll("_", " ").toUpperCase()}</span><h4>Alert #{a.id}</h4><p>{a.reason}</p><p>Status: {a.status}</p>{a.status !== "resolved" && <div className="alert-actions"><button className="dashboard-btn" disabled={busyAlert === a.id} onClick={() => updateAlert(a.id, "acknowledged")}>Acknowledge</button><button className="dashboard-btn" disabled={busyAlert === a.id} onClick={() => updateAlert(a.id, "resolved")}>Resolve</button></div>}</div></div>)}</div>}
      </section>
      {(summary?.role === "counsellor" || ["admin", "national_admin"].includes(summary?.role)) && <section className="dashboard-section" id="interventions"><div className="section-title"><h2>Record an Intervention</h2></div>
        <form onSubmit={saveIntervention} className="intervention-form"><div className="form-group"><label htmlFor="intervention-alert">Alert ID</label><input id="intervention-alert" type="number" min="1" required value={interventionForm.alert_id} onChange={(e) => setInterventionForm((v) => ({ ...v, alert_id: e.target.value }))} /></div><div className="form-group"><label htmlFor="intervention-action">Action</label><select id="intervention-action" value={interventionForm.action_type} onChange={(e) => setInterventionForm((v) => ({ ...v, action_type: e.target.value }))}><option>Follow-up scheduled</option><option>Contact attempted</option><option>Support provided</option><option>Escalated for review</option><option>Referral provided</option></select></div><div className="form-group"><label htmlFor="intervention-notes">Private notes (do not include unnecessary sensitive details)</label><textarea id="intervention-notes" maxLength={3000} value={interventionForm.notes} onChange={(e) => setInterventionForm((v) => ({ ...v, notes: e.target.value }))} /></div><button className="dashboard-btn" type="submit">Save Intervention</button>{interventionMessage && <p role="status">{interventionMessage}</p>}</form>
        <div className="section-title"><h2>Recent Intervention Activity</h2></div>
        {interventions.length === 0 ? <p>No intervention records are available yet.</p> : <div className="history-list">{interventions.map((row) => <div className="history-row" key={row.id}><strong>Alert #{row.alert_id}</strong><span>{row.action_type}</span><span className="history-status status-medium">Recorded</span></div>)}</div>}
      </section>}
      <div className="dashboard-warning"><i className="fa-solid fa-circle-info"></i> Automated text analysis is a prototype and is not a diagnosis. Review cases using your approved human-support procedures.</div>
    </main>
  </div>;
}
