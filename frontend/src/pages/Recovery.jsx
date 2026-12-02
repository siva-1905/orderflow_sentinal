
import { useState } from "react";
import { RefreshCw, CheckCircle, XCircle, Clock, Search } from "lucide-react";

const recoveryData = [
  {
    action_id: "ACT-0001-1",
    incident_id: "INC-0001",
    order_id: "ORD-1025",
    action_type: "retry",
    attempt_number: 1,
    automatic: true,
    result: "success",
    verified: true,
    idempotency_key: "ret-ORD-1025-001",
    notes: "Provisioning confirmed active",
    recorded_at: "2026-11-30T10:01:10Z",
  },
  {
    action_id: "ACT-0002-1",
    incident_id: "INC-0002",
    order_id: "ORD-1024",
    action_type: "retry",
    attempt_number: 1,
    automatic: true,
    result: "failed",
    verified: false,
    idempotency_key: "ret-ORD-1024-001",
    notes: "Server error continued after retry",
    recorded_at: "2026-11-30T10:05:10Z",
  },
  {
    action_id: "ACT-0003-1",
    incident_id: "INC-0003",
    order_id: "ORD-1023",
    action_type: "escalate",
    attempt_number: 1,
    automatic: false,
    result: "failed",
    verified: false,
    idempotency_key: "esc-ORD-1023-001",
    notes: "Rate limit requires operator attention",
    recorded_at: "2026-11-30T10:08:10Z",
  },
  {
    action_id: "ACT-0004-1",
    incident_id: "INC-0004",
    order_id: "ORD-1022",
    action_type: "fallback_route",
    attempt_number: 1,
    automatic: true,
    result: "success",
    verified: true,
    idempotency_key: "fb-ORD-1022-001",
    notes: "Fallback route completed successfully",
    recorded_at: "2026-11-30T10:12:10Z",
  },
];

function Recovery() {
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedAction, setSelectedAction] = useState(null);

  const filteredActions = recoveryData.filter((action) =>
    `${action.action_id} ${action.incident_id} ${action.order_id} ${action.action_type} ${action.result}`
      .toLowerCase()
      .includes(searchTerm.toLowerCase())
  );

  const successful = recoveryData.filter(
    (action) => action.result === "success"
  ).length;

  const failed = recoveryData.filter(
    (action) => action.result === "failed"
  ).length;

  const verified = recoveryData.filter(
    (action) => action.verified
  ).length;

  return (
    <div className="page-container">
      <div className="page-header">
        <div>
          <h1>Recovery Management</h1>
          <p>Monitor recovery attempts and their verification results.</p>
        </div>
      </div>

      <div className="stats-grid">
        <div className="stat-card">
          <p>Total Actions</p>
          <h2>{recoveryData.length}</h2>
        </div>
        <div className="stat-card">
          <p>Successful</p>
          <h2>{successful}</h2>
        </div>
        <div className="stat-card">
          <p>Failed</p>
          <h2>{failed}</h2>
        </div>
        <div className="stat-card">
          <p>Verified</p>
          <h2>{verified}</h2>
        </div>
      </div>

      <div className="table-card">
        <div className="table-header">
          <div>
            <h2>Recovery Attempts</h2>
            <p>Sample recovery action records</p>
          </div>

          <div className="search-box">
            <Search size={18} />
            <input
              type="text"
              placeholder="Search recovery actions..."
              value={searchTerm}
              onChange={(event) => setSearchTerm(event.target.value)}
            />
          </div>
        </div>

        <div className="table-responsive">
          <table>
            <thead>
              <tr>
                <th>Action ID</th>
                <th>Order ID</th>
                <th>Action Type</th>
                <th>Attempt</th>
                <th>Result</th>
                <th>Verified</th>
                <th>Details</th>
              </tr>
            </thead>

            <tbody>
              {filteredActions.map((action) => (
                <tr key={action.action_id}>
                  <td>{action.action_id}</td>
                  <td>{action.order_id}</td>
                  <td>{action.action_type}</td>
                  <td>{action.attempt_number}</td>
                  <td>
                    <span
                      className={`status-badge ${
                        action.result === "success"
                          ? "success"
                          : "failed"
                      }`}
                    >
                      {action.result}
                    </span>
                  </td>
                  <td>
                    {action.verified ? (
                      <CheckCircle size={18} color="green" />
                    ) : (
                      <XCircle size={18} color="red" />
                    )}
                  </td>
                  <td>
                    <button
                      className="view-button"
                      onClick={() => setSelectedAction(action)}
                    >
                      View
                    </button>
                  </td>
                </tr>
              ))}

              {filteredActions.length === 0 && (
                <tr>
                  <td colSpan="7">No recovery actions found.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {selectedAction && (
        <div
          className="modal-overlay"
          onClick={() => setSelectedAction(null)}
        >
          <div
            className="modal-content"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="modal-header">
              <div>
                <h2>Recovery Details</h2>
                <p>{selectedAction.action_id}</p>
              </div>
              <button
                className="close-button"
                onClick={() => setSelectedAction(null)}
              >
                ×
              </button>
            </div>

            <div className="modal-details">
              <p><strong>Incident ID:</strong> {selectedAction.incident_id}</p>
              <p><strong>Order ID:</strong> {selectedAction.order_id}</p>
              <p><strong>Action Type:</strong> {selectedAction.action_type}</p>
              <p><strong>Attempt Number:</strong> {selectedAction.attempt_number}</p>
              <p><strong>Automatic:</strong> {String(selectedAction.automatic)}</p>
              <p><strong>Result:</strong> {selectedAction.result}</p>
              <p><strong>Verified:</strong> {String(selectedAction.verified)}</p>
              <p><strong>Idempotency Key:</strong> {selectedAction.idempotency_key}</p>
              <p><strong>Notes:</strong> {selectedAction.notes}</p>
              <p><strong>Recorded At:</strong> {selectedAction.recorded_at}</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default Recovery;
