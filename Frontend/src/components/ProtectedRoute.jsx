import { useEffect, useState } from "react";
import { Navigate, Outlet } from "react-router-dom";
import { authApi } from "../api/client";

export default function ProtectedRoute({ allowedRoles }) {
  const [state, setState] = useState({ loading: true, user: null });
  useEffect(() => {
    let active = true;
    authApi.me().then((user) => { if (active) setState({ loading: false, user }); })
      .catch(() => { if (active) setState({ loading: false, user: null }); });
    return () => { active = false; };
  }, []);
  if (state.loading) return <div className="auth-page"><div className="auth-card"><p role="status">Checking your secure session...</p></div></div>;
  if (!state.user) return <Navigate to="/login" replace />;
  if (allowedRoles && !allowedRoles.includes(state.user.role)) return <Navigate to={state.user.role === "victim" ? "/victim-dashboard" : "/"} replace />;
  return <Outlet context={{ user: state.user }} />;
}
