
import { useEffect, useState } from "react";
import axios from "axios";

import {
  BrowserRouter,
  Routes,
  Route
} from "react-router-dom";

import Sidebar from "./components/Sidebar";
import Navbar from "./components/Navbar";

import Orders from "./pages/Orders";
import Diagnosis from "./pages/Diagnosis";
import Incidents from "./pages/Incidents";
import Recovery from "./pages/Recovery";
import Resolutions from "./pages/Resolutions";

import "./App.css";

// FastAPI backend address
const API_BASE_URL = "http://127.0.0.1:8000";

// Dashboard Home
function DashboardHome() {
  const [incidents, setIncidents] = useState([]);
  const [metrics, setMetrics] = useState(null);
  const [backendOnline, setBackendOnline] = useState(false);
  const [loading, setLoading] = useState(true);
  const [lastUpdated, setLastUpdated] = useState("");

  useEffect(() => {
    let isMounted = true;

    const fetchDashboardData = async () => {
      try {
        const [healthResponse, incidentsResponse, metricsResponse] =
  await Promise.allSettled([
    axios.get(`${API_BASE_URL}/health`),
    axios.get(`${API_BASE_URL}/incidents`),
    axios.get(`${API_BASE_URL}/metrics/summary`)
  ]);
        if (!isMounted) return;

        // Check backend health
        if (healthResponse.status === "fulfilled") {
          setBackendOnline(
            healthResponse.value.data?.status === "ok"
          );
        } else {
          setBackendOnline(false);
        }

        // Get incidents from backend
        if (incidentsResponse.status === "fulfilled") {
          const data = incidentsResponse.value.data;

          const incidentList = Array.isArray(data)
            ? data
            : data?.incidents || data?.items || [];

          setIncidents(incidentList);
        } else {
          console.error(
            "Unable to fetch incidents:",
            incidentsResponse.reason
          );
        }
        if (metricsResponse.status === "fulfilled") {
  setMetrics(metricsResponse.value.data);
} else {
  console.error(
    "Unable to fetch metrics:",
    metricsResponse.reason
  );
}

        setLastUpdated(new Date().toLocaleTimeString());

      } catch (error) {
        console.error("Dashboard update failed:", error);

        if (isMounted) {
          setBackendOnline(false);
        }

      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    };

    // Initial API request
    fetchDashboardData();

    // Refresh every 5 seconds
    const interval = setInterval(fetchDashboardData, 5000);

    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, []);

  // Calculate dashboard statistics
  const activeIncidents = incidents.filter(
    (incident) => incident.status !== "resolved"
  );

  const resolvedIncidents = incidents.filter(
    (incident) => incident.status === "resolved"
  );

  return (
    <div className="dashboard-content">

      {/* Page Heading */}
      <div className="page-heading">
        <div>
          <h1>OrderFlow Sentinel</h1>
          <p>
            AI-powered order monitoring and failure recovery
          </p>
        </div>

        <span className="system-status">
          <span className="status-dot"></span>
          {backendOnline
            ? "Backend Connected"
            : "Backend Offline"}
        </span>
      </div>

      {/* Dashboard Statistics */}
      <div className="stats-grid">

        <div className="stat-card">
          <p>Total Incidents</p>
          <h2>{incidents.length}</h2>
          <span>Retrieved from backend</span>
        </div>

        <div className="stat-card">
          <p>Active Incidents</p>
          <h2>{activeIncidents.length}</h2>
          <span>Awaiting resolution</span>
        </div>

        <div className="stat-card">
          <p>Resolved Incidents</p>
          <h2>{resolvedIncidents.length}</h2>
          <span>Successfully resolved</span>
        </div>

        <div className="stat-card">
          <p>Backend API</p>
          <h2>{backendOnline ? "Online" : "Offline"}</h2>
          <span>Live health check</span>
        </div>

      </div>
      {/* Live Metrics Summary */}
{metrics && (
  <>
    <h2>Live Metrics Summary</h2>

    <div className="stats-grid">
      <div className="stat-card">
        <p>Resolved</p>
        <h2>{metrics.resolved_count}</h2>
      </div>

      <div className="stat-card">
        <p>Escalated</p>
        <h2>{metrics.escalated_count}</h2>
      </div>

      <div className="stat-card">
        <p>Auto Resolved</p>
        <h2>{metrics.auto_resolved_count}</h2>
      </div>

      <div className="stat-card">
        <p>Auto Resolved %</p>
        <h2>
          {metrics.auto_resolved_percent ?? "—"}%
        </h2>
      </div>

      <div className="stat-card">
        <p>MTTR</p>
        <h2>
          {metrics.mttr_seconds != null
            ? `${metrics.mttr_seconds} s`
            : "—"}
        </h2>
      </div>
    </div>

    <div className="overview-grid">
      <div className="overview-panel">
        <h2>Incidents by Status</h2>
        {Object.entries(metrics.incidents_by_status || {}).map(
          ([status, count]) => (
            <p key={status}>
              {status.replaceAll("_", " ")}: {count}
            </p>
          )
        )}
      </div>

      <div className="overview-panel">
        <h2>Incidents by Failure Type</h2>
        {Object.entries(metrics.incidents_by_failure_type || {}).map(
          ([type, count]) => (
            <p key={type}>
              {type.replaceAll("_", " ")}: {count}
            </p>
          )
        )}
      </div>
    </div>
  </>
)}

      {/* Welcome Section */}
      <div className="welcome-card">
        <h2>Welcome to your command center</h2>

        <p>
          Monitor order journeys, detect API failures,
          investigate incidents, and track recovery actions
          from one place.
        </p>

        <p>
          <strong>Last Updated:</strong>{" "}
          {lastUpdated || "Waiting for backend..."}
        </p>

        <p>
          <strong>Automatic Refresh:</strong> Every 5 seconds
        </p>
      </div>

      {/* Overview Section */}
      <div className="overview-grid">

        {/* Recent Incidents */}
        <div className="overview-panel recent-incidents-panel">

          <div className="overview-panel-heading">
            <div>
              <h2>Live Recent Incidents</h2>
              <p>Latest incidents received from FastAPI</p>
            </div>

            <span className="overview-tag">
              Live Data
            </span>
          </div>

          {loading && (
            <p>Loading incidents...</p>
          )}

          {!loading && incidents.length === 0 && (
            <p>
              No incidents returned by the backend.
            </p>
          )}

          {incidents.slice(0, 8).map((incident, index) => (

            <div
              className="recent-incident"
              key={incident.incident_id || index}
            >

              <div>
                <strong>
                  {incident.incident_id || "Unknown ID"}
                </strong>

                <p>
                  {incident.order_id || "Unknown order"} ·{" "}
                  {(incident.failure_type || "Unknown failure")
                    .replaceAll("_", " ")}
                </p>

                <small>
                  {incident.failing_service || "Unknown service"}
                  {" · "}
                  {incident.status || "Unknown status"}
                </small>
              </div>

              <span
                className={
                  incident.risk_level === "high"
                    ? "incident-status-high"
                    : "incident-status-medium"
                }
              >
                {incident.risk_level || "Pending"}
              </span>

            </div>

          ))}

        </div>

        {/* Backend Information */}
        <div className="overview-panel">

          <div className="overview-panel-heading">
            <div>
              <h2>System Connection</h2>
              <p>Backend API connection details</p>
            </div>
          </div>

          <div className="service-health">
            <div className="service-health-heading">
              <strong>FastAPI Backend</strong>

              <span
                className={
                  backendOnline
                    ? "healthy-text"
                    : "warning-text"
                }
              >
                {backendOnline ? "Connected" : "Disconnected"}
              </span>
            </div>

            <p>http://127.0.0.1:8000</p>
          </div>

          <div className="service-health">
            <div className="service-health-heading">
              <strong>Incident Monitoring</strong>

              <span className="healthy-text">
                {loading ? "Loading" : "Updated"}
              </span>
            </div>

            <p>
              {incidents.length} incident records received
            </p>
          </div>

          <div className="service-health">
            <div className="service-health-heading">
              <strong>Data Refresh</strong>

              <span className="healthy-text">
                Active
              </span>
            </div>

            <p>Automatic refresh every 5 seconds</p>
          </div>

        </div>

      </div>

    </div>
  );
}

// Main Application Layout
function AppLayout() {
  return (
    <div className="app-layout">

      <Sidebar />

      <div className="main-area">

        <Navbar />

        <Routes>

          <Route
            path="/"
            element={<DashboardHome />}
          />

          <Route
            path="/orders"
            element={<Orders />}
          />

          <Route
            path="/incidents"
            element={<Incidents />}
          />

          <Route
            path="/diagnosis"
            element={<Diagnosis />}
          />

          <Route
            path="/recovery"
            element={<Recovery />}
          />
          <Route
  path="/resolutions"
  element={<Resolutions />}
/>

          <Route
            path="*"
            element={<DashboardHome />}
          />

        </Routes>

      </div>

    </div>
  );
}

// Root Application
function App() {
  return (
    <BrowserRouter>
      <AppLayout />
    </BrowserRouter>
  );
}

export default App;
