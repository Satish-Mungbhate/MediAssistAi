import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Home from "./pages/Home";
import Login from "./pages/Login";
import Register from "./pages/Register";
import VictimDashboard from "./pages/VictimDashboard";
import CounsellorDashboard from "./pages/CounsellorDashboard";
import DistrictDashboard from "./pages/DistrictDashboard";
import StateDashboard from "./pages/StateDashboard";
import NationalDashboard from "./pages/NationalDashboard";
import ProtectedRoute from "./components/ProtectedRoute";

function App() {
  return <BrowserRouter><Routes>
    <Route path="/" element={<Home />} />
    <Route path="/login" element={<Login />} />
    <Route path="/register" element={<Register />} />
    <Route element={<ProtectedRoute allowedRoles={["victim"]} />}><Route path="/victim-dashboard" element={<VictimDashboard />} /></Route>
    <Route element={<ProtectedRoute allowedRoles={["counsellor"]} />}><Route path="/counsellor-dashboard" element={<CounsellorDashboard />} /></Route>
    <Route element={<ProtectedRoute allowedRoles={["district"]} />}><Route path="/district-dashboard" element={<DistrictDashboard />} /></Route>
    <Route element={<ProtectedRoute allowedRoles={["state"]} />}><Route path="/state-dashboard" element={<StateDashboard />} /></Route>
    <Route element={<ProtectedRoute allowedRoles={["national", "national_admin", "admin"]} />}><Route path="/national-dashboard" element={<NationalDashboard />} /></Route>
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes></BrowserRouter>;
}
export default App;
