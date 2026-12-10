
import { useEffect, useState } from "react";
import "./App.css";

import Diagnosis from "./pages/Diagnosis";
import Incidents from "./pages/Incidents";
import Orders from "./pages/Orders";
import Recovery from "./pages/Recovery";
import { api } from "./services/api";
import ScenarioLab from "./pages/ScenarioLab";

const navigation = [
  { id: "overview", label: "Overview", icon: "◫" },
  { id: "orders", label: "Orders", icon: "▤" },
  { id: "events", label: "Live Events", icon: "⌁" },
  { id: "failures", label: "Failures", icon: "⚠" },
  { id: "scenarios", label: "Scenario Lab", icon: "⚡" },
  { id: "diagnosis", label: "AI Diagnosis", icon: "✧" },
  { id: "recovery", label: "Auto Recovery", icon: "↻" },
  { id: "resolutions", label: "Resolutions", icon: "✓" },
  { id: "analytics", label: "Analytics", icon: "▥" },
];

const lifecycleStages = [
  { name: "Detected", statuses: ["open", "new", "detected"] },
  { name: "Diagnosing", statuses: ["diagnosing", "diagnosed"] },
  { name: "Recovering", statuses: ["recovering"] },
  { name: "Resolved", statuses: ["resolved"] },
  { name: "Escalated", statuses: ["escalated", "awaiting_approval"] },
];

function DashboardHome({ metrics, incidents, loading, error }) {
  const [selectedFailure, setSelectedFailure] = useState("");
  const [selectedStatus, setSelectedStatus] = useState("");
  const [selectedStage, setSelectedStage] = useState("Payment");

  const total = metrics?.total_incidents ?? incidents.length;
  const resolved = metrics?.resolved_count ?? 0;
  const escalated = metrics?.escalated_count ?? 0;
  const active = Math.max(total - resolved, 0);
  const autoResolved = metrics?.auto_resolved_count ?? 0;
  const mttrHours =
  metrics?.mttr_seconds != null
    ? (Number(metrics.mttr_seconds) / 3600).toFixed(1)
    : "—";

  const failureTypes = metrics?.incidents_by_failure_type ?? {};
  const failureEntries = Object.entries(failureTypes);
  const statusTypes = metrics?.incidents_by_status ?? {};
const statusEntries = Object.entries(statusTypes);

  const failureTotal = failureEntries.reduce(
    (sum, [, count]) => sum + Number(count || 0),
    0
  );

  const chartColors = [
    "#10b981",
    "#38bdf8",
    "#fbbf24",
    "#f87171",
    "#a78bfa",
  ];

  let chartPosition = 0;

  const chartGradient = failureEntries.length
    ? `conic-gradient(${failureEntries
        .map(([type, count], index) => {
          const start = chartPosition;

          chartPosition += failureTotal
            ? (Number(count || 0) / failureTotal) * 100
            : 0;

          return `${chartColors[index % chartColors.length]} ${start}% ${chartPosition}%`;
        })
        .join(", ")})`
    : "conic-gradient(#243449 0% 100%)";

  const workflowStages = [
    { name: "Order Created", detail: "Order enters the platform" },
    { name: "Validation", detail: "Order data is checked" },
    { name: "Payment", detail: "Payment is processed" },
    { name: "Provisioning", detail: "Service is provisioned" },
    { name: "Completed", detail: "Order is completed" },
  ];

  const filteredIncidents = incidents.filter((incident) => {
    const matchesFailure =
      !selectedFailure || incident.failure_type === selectedFailure;

    const selectedLifecycle = lifecycleStages.find(
      (stage) => stage.name === selectedStatus
    );

    const matchesStatus =
      !selectedStatus ||
      selectedLifecycle?.statuses.includes(
        String(incident.status || "").toLowerCase()
      );

    return matchesFailure && matchesStatus;
  });

  return (
    <div className="page-container">
      <div className="page-heading">
        <div>
          <p className="eyebrow">SYSTEM OVERVIEW</p>
          <h1>OrderFlow Overview</h1>
          <p>
            Monitor order failures, AI diagnosis and recovery operations.
          </p>
        </div>

        <span className="live-indicator">
          <span /> Live platform
        </span>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="stats-grid">
        <StatCard title="Total Incidents" value={loading ? "..." : total} icon="◈" />
        <StatCard title="Active Incidents" value={loading ? "..." : active} icon="◉" />
        <StatCard title="Resolved" value={loading ? "..." : resolved} icon="✓" />
        <StatCard title="Escalated" value={loading ? "..." : escalated} icon="⚠" />
      </div>

      <section className="panel diagram-panel">
        <div className="panel-heading">
          <div>
            <h2>Order Processing Workflow</h2>
            <p>Conceptual view of the main order journey</p>
          </div>
          <span className="panel-tag">WORKFLOW</span>
        </div>

        <div className="workflow-diagram">
          {workflowStages.map((stage, index) => (
            <div className="workflow-item" key={stage.name}>
              <button
                className={`workflow-node ${
                  selectedStage === stage.name ? "selected" : ""
                }`}
                onClick={() => setSelectedStage(stage.name)}
              >
                <span className="workflow-number">0{index + 1}</span>
                <strong>{stage.name}</strong>
              </button>

              {index < workflowStages.length - 1 && (
                <span className="workflow-arrow">→</span>
              )}
            </div>
          ))}
        </div>

        <p className="diagram-detail">
          <strong>{selectedStage}:</strong>{" "}
          {workflowStages.find((stage) => stage.name === selectedStage)?.detail}
        </p>

        <p className="data-note">
          Illustrative workflow only — live order-stage data is not currently available.
        </p>
      </section>
<section className="panel diagram-panel">
  <div className="panel-heading">
    <div>
      <h2>Incidents by Status</h2>
      <p>Backend-reported incident status breakdown</p>
    </div>
    <span className="panel-tag">LIVE DATA</span>
  </div>

  {loading ? (
    <p className="empty-message">Loading status metrics...</p>
  ) : statusEntries.length === 0 ? (
    <p className="empty-message">No incident status data available.</p>
  ) : (
    statusEntries.map(([status, count]) => (
      <div className="metric-line" key={status}>
        <span>{status.replaceAll("_", " ")}</span>
        <strong>{count}</strong>
      </div>
    ))
  )}
</section>
      <div className="dashboard-grid">
        <section className="panel diagram-panel">
          <div className="panel-heading">
            <div>
              <h2>Incident Distribution</h2>
              <p>Backend incidents grouped by failure type</p>
            </div>
            <span className="panel-tag">LIVE DATA</span>
          </div>

          {loading ? (
            <p className="empty-message">Loading incident metrics...</p>
          ) : failureEntries.length === 0 ? (
            <p className="empty-message">No failure distribution data available.</p>
          ) : (
            <>
              <div className="distribution-layout">
                <div className="donut-chart" style={{ background: chartGradient }}>
                  <div className="donut-center">
                    <strong>{failureTotal}</strong>
                    <span>Incidents</span>
                  </div>
                </div>

                <div className="distribution-legend">
                  {failureEntries.map(([type, count], index) => (
                    <button
                      key={type}
                      className={`legend-item ${
                        selectedFailure === type ? "selected" : ""
                      }`}
                      onClick={() =>
                        setSelectedFailure(
                          selectedFailure === type ? "" : type
                        )
                      }
                    >
                      <span
                        className="legend-dot"
                        style={{
                          background: chartColors[index % chartColors.length],
                        }}
                      />
                      <span>{type.replaceAll("_", " ")}</span>
                      <strong>{count}</strong>
                    </button>
                  ))}
                </div>
              </div>

              <p className="diagram-detail">
                {selectedFailure
                  ? `Filtering incidents by ${selectedFailure.replaceAll("_", " ")}. Click again to clear.`
                  : "Select a failure type to filter the incident list below."}
              </p>
            </>
          )}
        </section>

        <section className="panel">
          <div className="panel-heading">
            <div>
              <h2>Recovery Performance</h2>
              <p>Backend-reported recovery metrics</p>
            </div>
          </div>

          <div className="performance-number">
            {metrics?.auto_resolved_percent ?? 0}%
          </div>

          <p className="muted">Auto-resolved incidents</p>

          <div className="metric-line">
            <span>Automatically resolved</span>
            <strong>{autoResolved}</strong>
          </div>
          <div className="metric-line">
  <span>Mean Time to Resolution</span>
  <strong>{mttrHours} hours</strong>
</div>

          <div className="metric-line">
            <span>Manually escalated</span>
            <strong>{escalated}</strong>
          </div>

          <div className="metric-line">
            <span>Resolved incidents</span>
            <strong>{resolved}</strong>
          </div>

          <p className="data-note">
            Based on backend-reported recovery metrics.
          </p>
        </section>
      </div>

      <section className="panel diagram-panel">
        <div className="panel-heading">
          <div>
            <h2>Incident Lifecycle</h2>
            <p>
              Select a stage to filter incidents by their current backend status
            </p>
          </div>
          <span className="panel-tag">LIVE DATA</span>
        </div>

        <div className="lifecycle-diagram">
          {lifecycleStages.map((stage) => {
            const count = incidents.filter((incident) =>
              stage.statuses.includes(
                String(incident.status || "").toLowerCase()
              )
            ).length;

            return (
              <button
                key={stage.name}
                className={`lifecycle-node ${
                  selectedStatus === stage.name ? "selected" : ""
                }`}
                onClick={() =>
                  setSelectedStatus(
                    selectedStatus === stage.name ? "" : stage.name
                  )
                }
              >
                <strong>{stage.name}</strong>
                <span>{count} incidents</span>
              </button>
            );
          })}
        </div>

        <div className="panel-heading incident-results-heading">
          <div>
            <h2>Recent Incidents</h2>
            <p>
              {selectedFailure || selectedStatus
                ? "Filtered backend incidents"
                : "Latest incidents reported by the backend"}
            </p>
          </div>

          {(selectedFailure || selectedStatus) && (
            <button
              className="clear-filter-button"
              onClick={() => {
                setSelectedFailure("");
                setSelectedStatus("");
              }}
            >
              Clear filters
            </button>
          )}
        </div>

        {loading ? (
          <p className="empty-message">Loading incidents...</p>
        ) : filteredIncidents.length === 0 ? (
          <p className="empty-message">
            No incidents match the selected filters.
          </p>
        ) : (
          <div className="incident-list">
            {filteredIncidents.slice(0, 6).map((incident) => (
              <div className="incident-row" key={incident.incident_id}>
                <div className="incident-icon">!</div>
                <div className="incident-info">
                  <strong>{incident.incident_id}</strong>
                  <span>
                    {incident.failure_type || "Unknown failure"} ·{" "}
                    {incident.failing_service || "Unknown service"}
                  </span>
                </div>
                <StatusBadge status={incident.status} />
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

function StatCard({ title, value, icon }) {
  return (
    <div className="stat-card">
      <div className="stat-card-top">
        <span>{title}</span>
        <span className="stat-icon">{icon}</span>
      </div>
      <h2>{value}</h2>
    </div>
  );
}

function StatusBadge({ status }) {
  const normalized = String(status || "unknown").toLowerCase();

  return (
    <span className={`status-badge ${normalized}`}>
      {status || "Unknown"}
    </span>
  );
}

function SimpleDataPage({ title, description, items, loading, error }) {
  return (
    <div className="page-container">
      <div className="page-heading">
        <div>
          <p className="eyebrow">ORDERFLOW PLATFORM</p>
          <h1>{title}</h1>
          <p>{description}</p>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <section className="panel">
        {loading ? (
          <p className="empty-message">Loading data...</p>
        ) : items.length === 0 ? (
          <p className="empty-message">
            No records available from the backend.
          </p>
        ) : (
          <div className="incident-list">
            {items.map((item, index) => (
              <div className="incident-row" key={item.event_id || item.incident_id || item.id || index}>
                <div className="incident-icon">◈</div>
                <div className="incident-info">
                  <strong>
                    {item.event_id || item.incident_id || item.id || `Record ${index + 1}`}
                  </strong>
                  <span>
                    {item.failure_type ||
                      item.title ||
                      item.description ||
                      item.service ||
                      item.status ||
                      "Backend record"}
                  </span>
                </div>
                {item.status && <StatusBadge status={item.status} />}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

function ResolutionsPage({ items, loading, error }) {
  return (
    <div className="page-container">
      <div className="page-heading">
        <div>
          <p className="eyebrow">ORDERFLOW PLATFORM</p>
          <h1>Resolutions</h1>
          <p>Backend resolution records and recovery actions.</p>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <section className="orders-table-card">
        <div className="table-header">
          <div>
            <h2>Resolution Records</h2>
            <p>Live data from the backend</p>
          </div>
          <span className="panel-tag">{items.length} RECORDS</span>
        </div>

        {loading ? (
          <p className="empty-message">Loading resolutions...</p>
        ) : items.length === 0 ? (
          <p className="empty-message">
            No resolution records available.
          </p>
        ) : (
          <div className="orders-table-scroll">
            <table className="orders-table">
              <thead>
                <tr>
                  <th>FAILURE TYPE</th>
                  <th>FAILING SERVICE</th>
                  <th>ACTION TYPE</th>
                  <th>NOTES</th>
                  <th>SOURCE INCIDENT ID</th>
                  <th>TIMES USED</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item, index) => (
                  <tr key={item.id || item.source_incident_id || index}>
                    <td>{item.failure_type || "—"}</td>
                    <td>{item.failing_service || "—"}</td>
                    <td>{item.action_type || "—"}</td>
                    <td>{item.notes || "—"}</td>
                    <td>{item.source_incident_id || "—"}</td>
                    <td>{item.times_used ?? 0}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

export default function App() {
  const [activePage, setActivePage] = useState("overview");
  const [metrics, setMetrics] = useState(null);
  const [incidents, setIncidents] = useState([]);
  const [events, setEvents] = useState([]);
  const [resolutions, setResolutions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [backendOnline, setBackendOnline] = useState(false);

  useEffect(() => {
    let mounted = true;

    async function loadData() {
      try {
        const [
          health,
          metricsResult,
          incidentsResult,
          eventsResult,
          resolutionsResult,
        ] = await Promise.all([
          api.health(),
          api.getMetrics(),
          api.getIncidents(),
          api.getEvents(),
          api.getResolutions(),
        ]);

        if (!mounted) return;

        setBackendOnline(Boolean(health));
        setMetrics(metricsResult);

        setIncidents(
          Array.isArray(incidentsResult)
            ? incidentsResult
            : incidentsResult?.incidents || []
        );

        setEvents(
          Array.isArray(eventsResult)
            ? eventsResult
            : eventsResult?.events || []
        );

        setResolutions(
          Array.isArray(resolutionsResult)
            ? resolutionsResult
            : resolutionsResult?.resolutions || []
        );

        setError("");
      } catch (err) {
        if (!mounted) return;

        setBackendOnline(false);
        setError(`Unable to load backend data: ${err.message}`);
      } finally {
        if (mounted) setLoading(false);
      }
    }

    loadData();

    const intervalId = setInterval(loadData, 10000);

    return () => {
      mounted = false;
      clearInterval(intervalId);
    };
  }, []);

  function renderPage() {
    switch (activePage) {
      case "orders":
        return <Orders />;

      case "failures":
        return <Incidents />;

        case "scenarios":
  return <ScenarioLab />;

      case "diagnosis":
        return <Diagnosis />;

      case "recovery":
        return <Recovery />;

      case "events":
        return (
          <SimpleDataPage
            title="Live Events"
            description="Recent events received by the platform."
            items={events}
            loading={loading}
            error={error}
          />
        );

      case "resolutions":
  return (
    <ResolutionsPage
      items={resolutions}
      loading={loading}
      error={error}
    />
  );

      case "analytics":
        return (
          <div className="page-container">
            <div className="page-heading">
              <div>
                <p className="eyebrow">PERFORMANCE INSIGHTS</p>
                <h1>Analytics</h1>
                <p>Operational metrics reported by the backend.</p>
              </div>
            </div>

            <div className="stats-grid">
              <StatCard
                title="Total Events"
                value={metrics?.total_events ?? 0}
                icon="⌁"
              />

              <StatCard
                title="Total Incidents"
                value={metrics?.total_incidents ?? 0}
                icon="◈"
              />

              <StatCard
                title="Resolved"
                value={metrics?.resolved_count ?? 0}
                icon="✓"
              />

              <StatCard
                title="MTTR (hours)"
                value={
                  metrics?.mttr_seconds != null
                    ? (Number(metrics.mttr_seconds) / 3600).toFixed(1)
                    : "—"
                }
                icon="◷"
              />
            </div>
<section className="panel analytics-info">
  <div className="panel-heading">
    <div>
      <h2>Incidents by Status</h2>
      <p>Backend-reported status breakdown</p>
    </div>
  </div>

  {Object.entries(metrics?.incidents_by_status ?? {}).length === 0 ? (
    <p className="empty-message">No status data available.</p>
  ) : (
    Object.entries(metrics?.incidents_by_status ?? {}).map(([status, count]) => (
      <div className="metric-line" key={status}>
        <span>{status.replaceAll("_", " ")}</span>
        <strong>{count}</strong>
      </div>
    ))
  )}
</section>

<section className="panel analytics-info">
  <div className="panel-heading">
    <div>
      <h2>Incidents by Failure Type</h2>
      <p>Backend-reported failure breakdown</p>
    </div>
  </div>

  {Object.entries(metrics?.incidents_by_failure_type ?? {}).length === 0 ? (
    <p className="empty-message">No failure data available.</p>
  ) : (
    Object.entries(metrics?.incidents_by_failure_type ?? {}).map(([type, count]) => (
      <div className="metric-line" key={type}>
        <span>{type.replaceAll("_", " ")}</span>
        <strong>{count}</strong>
      </div>
    ))
  )}
</section>
            <section className="panel analytics-info">
              <div className="panel-heading">
                <div>
                  <h2>Performance Summary</h2>
                  <p>Backend-reported operational estimates</p>
                </div>
              </div>

              <div className="metric-line">
                <span>Automatically resolved</span>
                <strong>{metrics?.auto_resolved_count ?? 0}</strong>
              </div>

              <div className="metric-line">
                <span>Manually escalated</span>
                <strong>{metrics?.escalated_count ?? 0}</strong>
              </div>

              <div className="metric-line">
                <span>Auto-resolution rate</span>
                <strong>{metrics?.auto_resolved_percent ?? 0}%</strong>
              </div>

              <p className="data-note">
                Metrics are backend-reported and may use in-memory calculations.
                Treat them as operational estimates.
              </p>
            </section>
          </div>
        );

      default:
        return (
          <DashboardHome
            metrics={metrics}
            incidents={incidents}
            loading={loading}
            error={error}
          />
        );
    }
  }

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">O</div>
          <div>
            <strong>OrderFlow</strong>
            <span>SENTINEL PLATFORM</span>
          </div>
        </div>

        <div className="nav-section-label">WORKSPACE</div>

        <nav className="sidebar-nav">
          {navigation.map((item) => (
            <button
              key={item.id}
              className={`nav-item ${
                activePage === item.id ? "active" : ""
              }`}
              onClick={() => setActivePage(item.id)}
            >
              <span className="nav-icon">{item.icon}</span>
              <span>{item.label}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <span
            className={`connection-dot ${
              backendOnline ? "online" : ""
            }`}
          />
          <div>
            <strong>
              {backendOnline ? "Backend connected" : "Backend offline"}
            </strong>
            <span>API · 127.0.0.1:8000</span>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb">
            Workspace <span>/</span>{" "}
            {navigation.find((item) => item.id === activePage)?.label}
          </div>

          <div className="topbar-right">
            <span className="environment-tag">LOCAL ENVIRONMENT</span>
            <div className="user-avatar">OF</div>
          </div>
        </header>

        {renderPage()}
      </main>
    </div>
  );
}
