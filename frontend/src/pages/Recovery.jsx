
import { useState, useEffect } from "react";
import { CheckCircle, XCircle, Search } from "lucide-react";

const API = "http://127.0.0.1:8000";

function Recovery() {
  const [incidents, setIncidents] = useState([]);
  const [actions, setActions] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedAction, setSelectedAction] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [approvingId, setApprovingId] = useState("");
  const [verifyingId, setVerifyingId] = useState("");
  const [message, setMessage] = useState("");
  const [recoveryIncident, setRecoveryIncident] = useState("INC-0001");
  const [recoveryResult, setRecoveryResult] = useState("failed");
  const [recoveryNotes, setRecoveryNotes] = useState("");

  async function loadRecovery() {
    try {
      setLoading(true);
      setError("");

      const response = await fetch(`${API}/incidents`);

      if (!response.ok) {
        throw new Error("Could not load incidents");
      }

      const data = await response.json();
      const list = Array.isArray(data) ? data : data.value ?? [];

      setIncidents(list);

      const results = await Promise.all(
        list.map(async (incident) => {
          const res = await fetch(
            `${API}/incidents/${incident.incident_id}/recovery`
          );

          if (!res.ok) {
            throw new Error("Could not load recovery records");
          }

          return res.json();
        })
      );

      setActions(results.flat());
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadRecovery();
  }, []);

  async function approveIncident(incidentId) {
    try {
      setApprovingId(incidentId);
      setMessage("");

      const response = await fetch(
        `${API}/incidents/${incidentId}/approval`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify({
            decision: "approve",
            operator: "admin",
            notes: "Approved for controlled recovery"
          })
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : JSON.stringify(data.detail || data)
        );
      }

      setMessage(`${incidentId} approved successfully.`);
      await loadRecovery();
    } catch (err) {
      setMessage(`Error: ${err.message}`);
    } finally {
      setApprovingId("");
    }
  }

  async function recordRecovery() {
    try {
      setMessage("Checking recovery permission...");

      const idempotencyKey =
        `ui-${recoveryIncident}-${Date.now()}`;

      const checkResponse = await fetch(
        `${API}/incidents/${recoveryIncident}/recovery/check`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify({
            action_type: "retry",
            attempt_number: 1,
            automatic: false,
            idempotency_key: idempotencyKey
          })
        }
      );

      const checkData = await checkResponse.json();

      if (!checkResponse.ok) {
        const detail = checkData.detail;
        throw new Error(
          typeof detail === "string"
            ? detail
            : JSON.stringify(detail || checkData)
        );
      }

      if (!checkData.allowed) {
        throw new Error(
          checkData.duplicate
            ? "This recovery request is a duplicate."
            : "Recovery is not allowed."
        );
      }

      const attemptNumber = checkData.next_attempt_number;

      setMessage("Recording recovery attempt...");

      const response = await fetch(
        `${API}/incidents/${recoveryIncident}/recovery`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify({
            action_type: "retry",
            attempt_number: attemptNumber,
            automatic: false,
            result: recoveryResult,
            verified: false,
            idempotency_key: idempotencyKey,
            notes: recoveryNotes || "Manual recovery attempt"
          })
        }
      );

      const data = await response.json();

      if (!response.ok) {
        const detail = data.detail;
        throw new Error(
          typeof detail === "string"
            ? detail
            : JSON.stringify(detail || data)
        );
      }

      setMessage(
        `Recovery attempt ${attemptNumber} recorded successfully!`
      );

      await loadRecovery();
    } catch (err) {
      setMessage(`Error: ${err.message}`);
    }
  }

  async function verifyRecovery(incidentId, attemptNumber) {
    const verificationId = `${incidentId}-${attemptNumber}`;

    try {
      setVerifyingId(verificationId);
      setMessage("Verifying recovery...");

      const response = await fetch(
        `${API}/incidents/${incidentId}/recovery/${attemptNumber}/verify`,
        {
          method: "POST"
        }
      );

      const data = await response.json();

      if (!response.ok) {
        const detail = data.detail;
        throw new Error(
          typeof detail === "string"
            ? detail
            : JSON.stringify(detail || data)
        );
      }

      setMessage("Recovery verified successfully!");
      await loadRecovery();
    } catch (err) {
      setMessage(`Verification error: ${err.message}`);
    } finally {
      setVerifyingId("");
    }
  }

  const waitingIncidents = incidents.filter(
  incident => incident.status === "awaiting_approval"
);

  const recoveringIncidents = incidents.filter(
    incident => incident.status === "recovering"
  );

  const filteredActions = actions.filter(action =>
    `${action.action_id} ${action.incident_id} ${action.action_type} ${action.result}`
      .toLowerCase()
      .includes(searchTerm.toLowerCase())
  );

  const successful = actions.filter(
    action => action.result === "success"
  ).length;

  const failed = actions.filter(
    action => action.result === "failed"
  ).length;

  const verified = actions.filter(
    action => action.verified
  ).length;

  const getOrder = id =>
    incidents.find(i => i.incident_id === id)?.order_id || "Unknown";

  return (
    <div className="page-container">
      <div className="page-header">
        <div>
          <h1>Recovery Management</h1>
          <p>Monitor recovery attempts and approve incidents.</p>
        </div>

        <button className="view-button" onClick={loadRecovery}>
          Refresh
        </button>
      </div>

      {message && <p>{message}</p>}

      <div className="stats-grid">
        <div className="stat-card">
          <p>Total Actions</p>
          <h2>{actions.length}</h2>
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
            <h2>Incidents Waiting for Approval</h2>
            <p>Approve an incident before starting recovery.</p>
          </div>
        </div>

        {waitingIncidents.length === 0 ? (
          <p>No incidents are waiting for approval.</p>
        ) : (
          <div className="table-responsive">
            <table>
              <thead>
                <tr>
                  <th>Incident ID</th>
                  <th>Order ID</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {waitingIncidents.map(incident => (
                  <tr key={incident.incident_id}>
                    <td>{incident.incident_id}</td>
                    <td>{incident.order_id}</td>
                    <td>{incident.status}</td>
                    <td>
                      <button
                        className="view-button"
                        disabled={approvingId === incident.incident_id}
                        onClick={() =>
                          approveIncident(incident.incident_id)
                        }
                      >
                        {approvingId === incident.incident_id
                          ? "Approving..."
                          : "Approve"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="table-card">
        <h2>Record Recovery Attempt</h2>
        <p>Select the approved incident and record the attempt.</p>

        <label>Incident</label>
        <select
          value={recoveryIncident}
          onChange={e => setRecoveryIncident(e.target.value)}
        >
          {recoveringIncidents.map(incident => (
            <option
              key={incident.incident_id}
              value={incident.incident_id}
            >
              {incident.incident_id} - {incident.order_id}
            </option>
          ))}
        </select>

        <label>Recovery Result</label>
        <select
          value={recoveryResult}
          onChange={e => setRecoveryResult(e.target.value)}
        >
          <option value="failed">Failed</option>
          <option value="success">Success</option>
        </select>

        <label>Notes</label>
        <input
          value={recoveryNotes}
          onChange={e => setRecoveryNotes(e.target.value)}
          placeholder="Enter recovery notes"
        />

        <button
          className="view-button"
          onClick={recordRecovery}
          disabled={recoveringIncidents.length === 0}
        >
          Record Recovery
        </button>
      </div>

      <div className="table-card">
        <div className="table-header">
          <div>
            <h2>Recovery Attempts</h2>
            <p>Records retrieved from your backend API.</p>
          </div>

          <div className="search-box">
            <Search size={18} />
            <input
              placeholder="Search recovery actions..."
              value={searchTerm}
              onChange={e => setSearchTerm(e.target.value)}
            />
          </div>
        </div>

        {loading ? (
          <p>Loading recovery records...</p>
        ) : error ? (
          <p style={{ color: "red" }}>{error}</p>
        ) : (
          <div className="table-responsive">
            <table>
              <thead>
                <tr>
                  <th>Action ID</th>
                  <th>Incident ID</th>
                  <th>Order ID</th>
                  <th>Action Type</th>
                  <th>Attempt</th>
                  <th>Result</th>
                  <th>Verified</th>
                  <th>Details</th>
                </tr>
              </thead>

              <tbody>
                {filteredActions.map(action => {
                  const verificationId =
                    `${action.incident_id}-${action.attempt_number}`;

                  return (
                    <tr key={action.action_id}>
                      <td>{action.action_id}</td>
                      <td>{action.incident_id}</td>
                      <td>{getOrder(action.incident_id)}</td>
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
                        ) : action.result === "success" ? (
                          <button
                            className="view-button"
                            disabled={verifyingId === verificationId}
                            onClick={() =>
                              verifyRecovery(
                                action.incident_id,
                                action.attempt_number
                              )
                            }
                          >
                            {verifyingId === verificationId
                              ? "Verifying..."
                              : "Verify"}
                          </button>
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
                  );
                })}

                {filteredActions.length === 0 && (
                  <tr>
                    <td colSpan="8">No recovery actions found.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {selectedAction && (
        <div
          className="modal-overlay"
          onClick={() => setSelectedAction(null)}
        >
          <div
            className="modal-content"
            onClick={e => e.stopPropagation()}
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
              <p>
                <strong>Incident:</strong> {selectedAction.incident_id}
              </p>
              <p>
                <strong>Order:</strong> {getOrder(selectedAction.incident_id)}
              </p>
              <p>
                <strong>Action:</strong> {selectedAction.action_type}
              </p>
              <p>
                <strong>Attempt:</strong> {selectedAction.attempt_number}
              </p>
              <p>
                <strong>Automatic:</strong> {String(selectedAction.automatic)}
              </p>
              <p>
                <strong>Result:</strong> {selectedAction.result}
              </p>
              <p>
                <strong>Verified:</strong> {String(selectedAction.verified)}
              </p>
              <p>
                <strong>Idempotency Key:</strong>{" "}
                {selectedAction.idempotency_key || "N/A"}
              </p>
              <p>
                <strong>Notes:</strong> {selectedAction.notes || "N/A"}
              </p>
              <p>
                <strong>Recorded At:</strong> {selectedAction.recorded_at}
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default Recovery;
