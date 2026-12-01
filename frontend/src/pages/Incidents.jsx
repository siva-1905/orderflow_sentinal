
import { useState } from "react";
import { AlertTriangle, Search, Eye } from "lucide-react";

const incidentData = [
  {
    id: "INC-1001",
    order: "ORD-1025",
    type: "HTTP 504 - API Timeout",
    service: "Provisioning API",
    severity: "High",
    status: "Investigating",
    time: "11:15 AM"
  },
  {
    id: "INC-1002",
    order: "ORD-1024",
    type: "HTTP 500 - Internal Server Error",
    service: "Order Management API",
    severity: "High",
    status: "Detected",
    time: "11:20 AM"
  },
  {
    id: "INC-1003",
    order: "ORD-1023",
    type: "HTTP 429 - Rate Limiting",
    service: "Payment API",
    severity: "Medium",
    status: "Recovering",
    time: "11:25 AM"
  },
  {
    id: "INC-1004",
    order: "ORD-1022",
    type: "Queue Backlog",
    service: "Order Queue",
    severity: "Medium",
    status: "Investigating",
    time: "11:30 AM"
  },
  {
    id: "INC-1005",
    order: "ORD-1021",
    type: "Missing Callback",
    service: "Provisioning Service",
    severity: "Medium",
    status: "Detected",
    time: "11:35 AM"
  },
  {
    id: "INC-1006",
    order: "ORD-1020",
    type: "Address Validation Failure",
    service: "Address Validation API",
    severity: "High",
    status: "Detected",
    time: "11:40 AM"
  }
];

function Incidents() {
  const [search, setSearch] = useState("");
  const [selectedIncident, setSelectedIncident] = useState(null);

  const filteredIncidents = incidentData.filter((incident) =>
    `${incident.id} ${incident.order} ${incident.type} ${incident.status}`
      .toLowerCase()
      .includes(search.toLowerCase())
  );

  return (
    <div className="dashboard-content">
      <div className="page-heading">
        <div>
          <h1>Incident Management</h1>
          <p>Monitor, investigate and track order failures</p>
        </div>
      </div>

      <div className="stats-grid">
        <div className="stat-card">
          <p>Total Incidents</p>
          <h2>{incidentData.length}</h2>
          <span>Recorded incidents</span>
        </div>

        <div className="stat-card">
          <p>High Severity</p>
          <h2 className="red-text">
            {incidentData.filter(i => i.severity === "High").length}
          </h2>
          <span>Requires attention</span>
        </div>

        <div className="stat-card">
          <p>Investigating</p>
          <h2 className="blue-text">
            {incidentData.filter(i => i.status === "Investigating").length}
          </h2>
          <span>Under investigation</span>
        </div>

        <div className="stat-card">
          <p>Recovering</p>
          <h2 className="green-text">
            {incidentData.filter(i => i.status === "Recovering").length}
          </h2>
          <span>Recovery in progress</span>
        </div>
      </div>

      <div className="orders-table-card">
        <div className="table-header">
          <div>
            <h2>Detected Incidents</h2>
            <p>All recorded failure scenarios</p>
          </div>

          <div className="orders-search">
            <Search size={18} />
            <input
              type="text"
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
              {filteredIncidents.map((incident) => (
                <tr key={incident.id}>
                  <td className="order-id">{incident.id}</td>
                  <td>{incident.order}</td>
                  <td>{incident.type}</td>
                  <td>{incident.service}</td>
                  <td>
                    <span className={`order-status ${incident.severity === "High" ? "failed" : "processing"}`}>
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
              ))}

              {filteredIncidents.length === 0 && (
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
              <p><strong>Order:</strong> {selectedIncident.order}</p>
              <p><strong>Failure:</strong> {selectedIncident.type}</p>
              <p><strong>Service:</strong> {selectedIncident.service}</p>
              <p><strong>Severity:</strong> {selectedIncident.severity}</p>
              <p><strong>Status:</strong> {selectedIncident.status}</p>
              <p><strong>Detected:</strong> {selectedIncident.time}</p>
            </div>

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
