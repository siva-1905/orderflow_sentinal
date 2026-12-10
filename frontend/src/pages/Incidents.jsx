
import { useState, useEffect } from "react";
import { Search, Eye } from "lucide-react";
import { getIncidents } from "../services/api";

function Incidents() {
  const [incidentData, setIncidentData] = useState([]);
  const [search, setSearch] = useState("");
  const [selectedIncident, setSelectedIncident] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [auditLogs, setAuditLogs] = useState([]);
const [auditLoading, setAuditLoading] = useState(false);
const [showAudit, setShowAudit] = useState(false);

  // Fetch real incidents from the backend
  useEffect(() => {
    getIncidents()
      .then((data) => {
        setIncidentData(data);
        setError("");
      })
      .catch((err) => {
        setError(err.message || "Failed to load incidents");
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  // Convert backend fields into dashboard display fields
  const formattedIncidents = incidentData.map((incident) => ({
    id: incident.incident_id,
    order: incident.order_id,
    type: incident.failure_type,
    service: incident.failing_service,
    severity: incident.risk_level
      ? incident.risk_level.charAt(0).toUpperCase() +
        incident.risk_level.slice(1)
      : "Not diagnosed",
    status: incident.status,
    time: incident.created_at
      ? new Date(incident.created_at).toLocaleString()
      : "N/A",
    rootCause: incident.root_cause,
    confidence: incident.confidence,
    recommendedAction: incident.recommended_action,
    evidence: incident.evidence || [],
  }));
 
async function loadAudit(incidentId) {
  try {
    setAuditLoading(true);
    setShowAudit(true);

    const response = await fetch(
      `http://127.0.0.1:8000/incidents/${incidentId}/audit`
    );

    if (!response.ok) {
      throw new Error("Could not load audit history");
    }

    const data = await response.json();
    setAuditLogs(Array.isArray(data) ? data : []);
  } catch (err) {
    setAuditLogs([]);
    alert(err.message);
  } finally {
    setAuditLoading(false);
  }
}


  // Search incidents
  const filteredIncidents = formattedIncidents.filter((incident) =>
    `${incident.id} ${incident.order} ${incident.type} ${incident.service} ${incident.status}`
      .toLowerCase()
      .includes(search.toLowerCase())
  );

  // Dashboard statistics
  const highSeverityCount = formattedIncidents.filter(
    (i) => i.severity === "High"
  ).length;

  const investigatingCount = formattedIncidents.filter(
    (i) => i.status === "investigating"
  ).length;

  const recoveringCount = formattedIncidents.filter(
    (i) => i.status === "recovering"
  ).length;

  return (
    <div className="dashboard-content incident-page">
      <div className="page-heading">
        <div>
          <h1>Incident Management</h1>
          <p>Monitor, investigate and track order failures</p>
        </div>
      </div>

      {/* Statistics */}
      <div className="stats-grid">
        <div className="stat-card">
          <p>Total Incidents</p>
          <h2>{formattedIncidents.length}</h2>
          <span>Recorded incidents</span>
        </div>

        <div className="stat-card">
          <p>High Severity</p>
          <h2 className="red-text">{highSeverityCount}</h2>
          <span>Requires attention</span>
        </div>

        <div className="stat-card">
          <p>Investigating</p>
          <h2 className="blue-text">{investigatingCount}</h2>
          <span>Under investigation</span>
        </div>

        <div className="stat-card">
          <p>Recovering</p>
          <h2 className="green-text">{recoveringCount}</h2>
          <span>Recovery in progress</span>
        </div>
      </div>

      {/* Incidents Table */}
      <div className="orders-table-card">
        <div className="table-header">
          <div>
            <h2>Detected Incidents</h2>
            <p>All recorded failure scenarios</p>
          </div>

          <div className="orders-search">
            <Search size={18} />
            <input
  id="incident-search"
  name="incidentSearch"
  type="text"
  aria-label="Search incidents"
  placeholder="Search incidents..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
        </div>

        <div className="table-scroll">
          <table className="orders-table">
            <thead>
              <tr>
                <th>Incident ID</th>
                <th>Order ID</th>
                <th>Failure Type</th>
                <th>Service</th>
                <th>Severity</th>
                <th>Status</th>
                <th>Time</th>
                <th>Action</th>
              </tr>
            </thead>

            <tbody>
              {loading ? (
                <tr>
                  <td colSpan="8" className="empty-orders">
                    Loading incidents...
                  </td>
                </tr>
              ) : error ? (
                <tr>
                  <td colSpan="8" className="empty-orders">
                    {error}
                  </td>
                </tr>
              ) : filteredIncidents.length > 0 ? (
                filteredIncidents.map((incident) => (
                  <tr key={incident.id}>
                    <td className="order-id">{incident.id}</td>
                    <td>{incident.order}</td>
                    <td>{incident.type}</td>
                    <td>{incident.service}</td>

                    <td>
                      <span
                        className={`order-status ${
                          incident.severity === "High"
                            ? "failed"
                            : incident.severity === "Medium"
                            ? "processing"
                            : ""
                        }`}
                      >
                        {incident.severity}
                      </span>
                    </td>

                    <td>{incident.status}</td>
                    <td>{incident.time}</td>

                    <td>
                      <button
                        className="view-button"
                        onClick={() => setSelectedIncident(incident)}
                      >
                        <Eye size={16} />
                        View
                      </button>
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan="8" className="empty-orders">
                    No matching incidents found.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Incident Details Modal */}
      {selectedIncident && (
        <div
          className="modal-overlay"
          onClick={() => setSelectedIncident(null)}
        >
          <div
            className="order-modal"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-header">
              <div>
                <h2>Incident Details</h2>
                <p>{selectedIncident.id}</p>
              </div>

              <button
                className="modal-close"
                onClick={() => setSelectedIncident(null)}
              >
                ×
              </button>
            </div>

            <div className="modal-details">
              <p>
                <strong>Order:</strong> {selectedIncident.order}
              </p>

              <p>
                <strong>Failure:</strong> {selectedIncident.type}
              </p>

              <p>
                <strong>Service:</strong> {selectedIncident.service}
              </p>

              <p>
                <strong>Severity:</strong> {selectedIncident.severity}
              </p>

              <p>
                <strong>Status:</strong> {selectedIncident.status}
              </p>

              <p>
                <strong>Detected:</strong> {selectedIncident.time}
              </p>

              <p>
                <strong>Root Cause:</strong>{" "}
                {selectedIncident.rootCause || "Not diagnosed yet"}
              </p>

              <p>
                <strong>Confidence:</strong>{" "}
                {selectedIncident.confidence != null
                  ? `${(selectedIncident.confidence * 100).toFixed(0)}%`
                  : "Not available"}
              </p>

              <p>
                <strong>Recommended Action:</strong>{" "}
                {selectedIncident.recommendedAction || "Not available"}
              </p>

              <p>
                <strong>Evidence:</strong>
              </p>

              <ul>
                {selectedIncident.evidence.map((item, index) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>
            </div>
{showAudit && (
  <div className="modal-details">
    <h3>Audit Trail</h3>
    {auditLoading ? (
      <p>Loading audit history...</p>
    ) : auditLogs.length === 0 ? (
      <p>No audit records found.</p>
    ) : (
      <ul>
        {auditLogs.map((log, index) => (
          <li key={log.id || index}>
            <strong>{log.action}</strong>
<p>Time: {new Date(log.time).toLocaleString()}</p>
<p>Actor: {log.actor}</p>
<p>Details: {log.detail}</p>
          </li>
        ))}
      </ul>
    )}
  </div>
)}
<button
  className="modal-action"
  onClick={() => loadAudit(selectedIncident.id)}
>
  View Audit Trail
</button>
            
            <button
              
              className="modal-action"
              onClick={() => setSelectedIncident(null)}
            >
              Close Details
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export default Incidents;
