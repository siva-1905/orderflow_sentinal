
import { BrowserRouter, Routes, Route } from "react-router-dom";
import Sidebar from "./components/Sidebar";
import Navbar from "./components/Navbar";
import Orders from "./pages/Orders";
import Diagnosis from "./pages/Diagnosis";
import "./App.css";

function DashboardHome() {
  return (
    <div className="dashboard-content">
      <div className="page-heading">
        <div>
          <h1>OrderFlow Sentinel</h1>
          <p>AI-powered order monitoring and failure recovery</p>
        </div>
        <span className="system-status">
          <span className="status-dot"></span>
          All Systems Operational
        </span>
      </div>

      <div className="stats-grid">
        <div className="stat-card">
          <p>Total Orders</p>
          <h2>1,284</h2>
          <span>Orders monitored</span>
        </div>

        <div className="stat-card">
          <p>Active Incidents</p>
          <h2>12</h2>
          <span>Awaiting resolution</span>
        </div>

        <div className="stat-card">
          <p>Successful Recoveries</p>
          <h2>96.8%</h2>
          <span>Automated recovery rate</span>
        </div>

        <div className="stat-card">
          <p>API Health</p>
          <h2>99.4%</h2>
          <span>Service availability</span>
        </div>
      </div>

      <div className="welcome-card">
        <h2>Welcome to your command center</h2>
        <p>
          Monitor order journeys, detect API failures, investigate incidents,
          and track AI-powered recovery actions from one place.
        </p>
      </div>
    </div>
  );
}

function AppLayout() {
  return (
    <div className="app-layout">
      <Sidebar />
      <div className="main-area">
        <Navbar />
        <Routes>
  <Route path="/" element={<DashboardHome />} />
  <Route path="/orders" element={<Orders />} />
  <Route path="/diagnosis" element={<Diagnosis />} />
  <Route path="*" element={<DashboardHome />} />
</Routes>
      </div>
    </div>
  );
}

function App() {
  return (
    <BrowserRouter>
      <AppLayout />
    </BrowserRouter>
  );
}

export default App;
