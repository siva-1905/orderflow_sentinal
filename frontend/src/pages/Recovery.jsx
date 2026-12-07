
import { useState, useEffect, useCallback } from "react";
import {
  CheckCircle,
  XCircle,
  Search,
  RefreshCw,
  ShieldCheck,
  AlertTriangle,
  Activity,
  ClipboardCheck,
  Clock,
  Eye,
  X,
  RotateCw,
  ShieldAlert
} from "lucide-react";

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
  const [recording, setRecording] = useState(false);
  const [message, setMessage] = useState("");
  const [recoveryIncident, setRecoveryIncident] = useState("");
  const [recoveryResult, setRecoveryResult] = useState("failed");
  const [recoveryNotes, setRecoveryNotes] = useState("");

  const loadRecovery = useCallback(async () => {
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

      const recovering = list.filter(
        incident => incident.status === "recovering"
      );

      setRecoveryIncident(current => {
        if (recovering.some(i => i.incident_id === current)) {
          return current;
        }
        return recovering[0]?.incident_id || "";
      });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRecovery();
    const timer = setInterval(loadRecovery, 10000);

    return () => clearInterval(timer);
  }, [loadRecovery]);

  async function approveIncident(incidentId) {
    try {
      setApprovingId(incidentId);
      setMessage("");

      const response = await fetch(
        `${API}/incidents/${incidentId}/approval`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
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
    if (!recoveryIncident) {
      setMessage("No recovering incident is available.");
      return;
    }

    try {
      setRecording(true);
      setMessage("Checking recovery permission...");

      const idempotencyKey =
        `ui-${recoveryIncident}-${Date.now()}`;

      const checkResponse = await fetch(
        `${API}/incidents/${recoveryIncident}/recovery/check`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
  action_type: "retry",
  attempt_number: actions.filter(
    action => action.incident_id === recoveryIncident
  ).length + 1,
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
          headers: { "Content-Type": "application/json" },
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

      setMessage(`Recovery attempt ${attemptNumber} recorded successfully.`);
      setRecoveryNotes("");
      await loadRecovery();
    } catch (err) {
      setMessage(`Error: ${err.message}`);
    } finally {
      setRecording(false);
    }
  }

  async function verifyRecovery(incidentId, attemptNumber) {
    const verificationId = `${incidentId}-${attemptNumber}`;

    try {
      setVerifyingId(verificationId);
      setMessage("Verifying recovery...");

      const response = await fetch(
        `${API}/incidents/${incidentId}/recovery/${attemptNumber}/verify`,
        { method: "POST" }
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

      setMessage("Recovery verification completed.");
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
    <div className="recovery-page">
      <div className="recovery-header">
        <div>
          <div className="recovery-eyebrow">
            <ShieldCheck size={15} />
            CONTROLLED OPERATIONS
          </div>
          <h1>Auto Recovery</h1>
          <p>Monitor recovery attempts, manage approvals and verify outcomes.</p>
        </div>

        <button
          className="recovery-refresh"
          onClick={loadRecovery}
          disabled={loading}
        >
          <RefreshCw size={16} className={loading ? "recovery-spinning" : ""} />
          Refresh
        </button>
      </div>

      {message && (
        <div className={`recovery-message ${
          message.startsWith("Error") ||
          message.startsWith("Verification error")
            ? "recovery-message-error"
            : "recovery-message-info"
        }`}>
          <Activity size={17} />
          <span>{message}</span>
        </div>
      )}

      {error && (
        <div className="recovery-message recovery-message-error">
          <AlertTriangle size={17} />
          {error}
        </div>
      )}

      <div className="recovery-stats">
        <div className="recovery-stat">
          <div className="recovery-stat-icon">
            <Activity size={20} />
          </div>
          <span>Total Actions</span>
          <strong>{actions.length}</strong>
          <small>Recorded attempts</small>
        </div>

        <div className="recovery-stat">
          <div className="recovery-stat-icon recovery-green">
            <CheckCircle size={20} />
          </div>
          <span>Successful</span>
          <strong>{successful}</strong>
          <small>Reported successes</small>
        </div>

        <div className="recovery-stat">
          <div className="recovery-stat-icon recovery-red">
            <XCircle size={20} />
          </div>
          <span>Failed</span>
          <strong>{failed}</strong>
          <small>Reported failures</small>
        </div>

        <div className="recovery-stat">
          <div className="recovery-stat-icon recovery-blue">
            <ShieldCheck size={20} />
          </div>
          <span>Verified</span>
          <strong>{verified}</strong>
          <small>Verified attempts</small>
        </div>
      </div>

      <div className="recovery-section-grid">
        <section className="recovery-panel">
          <div className="recovery-panel-heading">
            <div className="recovery-heading-icon">
              <ShieldAlert size={19} />
            </div>
            <div>
              <h2>Approval Queue</h2>
              <p>Incidents requiring operator approval</p>
            </div>
            <span className="recovery-count">{waitingIncidents.length}</span>
          </div>

          {loading ? (
            <div className="recovery-empty">Loading approval queue...</div>
          ) : waitingIncidents.length === 0 ? (
            <div className="recovery-empty">
              <CheckCircle size={25} />
              <strong>No pending approvals</strong>
              <span>There are no incidents awaiting approval.</span>
            </div>
          ) : (
            <div className="recovery-approval-list">
              {waitingIncidents.map(incident => (
                <div className="recovery-approval-item" key={incident.incident_id}>
                  <div>
                    <strong>{incident.incident_id}</strong>
                    <span>{incident.order_id || "Unknown order"}</span>
                    <small>{incident.status}</small>
                  </div>
                  <button
                    className="recovery-action-button"
                    disabled={approvingId === incident.incident_id}
                    onClick={() => approveIncident(incident.incident_id)}
                  >
                    {approvingId === incident.incident_id
                      ? "Approving..."
                      : "Approve"}
                  </button>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="recovery-panel">
          <div className="recovery-panel-heading">
            <div className="recovery-heading-icon">
              <RotateCw size={19} />
            </div>
            <div>
              <h2>Record Recovery</h2>
              <p>Record a manual recovery attempt</p>
            </div>
          </div>

          <div className="recovery-form">
           <label htmlFor="recovery-incident">Incident</label>
<select
  id="recovery-incident"
  name="recoveryIncident"
  value={recoveryIncident}
              onChange={e => setRecoveryIncident(e.target.value)}
              disabled={recoveringIncidents.length === 0}
            >
              {recoveringIncidents.length === 0 ? (
                <option value="">No recovering incidents</option>
              ) : (
                recoveringIncidents.map(incident => (
                  <option
                    key={incident.incident_id}
                    value={incident.incident_id}
                  >
                    {incident.incident_id} — {incident.order_id}
                  </option>
                ))
              )}
            </select>

            <label htmlFor="recovery-result">Reported Result</label>
<select
  id="recovery-result"
  name="recoveryResult"
  value={recoveryResult}
              onChange={e => setRecoveryResult(e.target.value)}
            >
              <option value="failed">Failed</option>
              <option value="success">Success</option>
            </select>

            <label htmlFor="recovery-notes">Recovery Notes</label>
<input
  id="recovery-notes"
  name="recoveryNotes"
  value={recoveryNotes}
              onChange={e => setRecoveryNotes(e.target.value)}
              placeholder="Describe the recovery attempt..."
            />

            <button
              className="recovery-submit-button"
              onClick={recordRecovery}
              disabled={recording || recoveringIncidents.length === 0}
            >
              <RotateCw size={16} />
              {recording ? "Recording..." : "Record Attempt"}
            </button>

            <p className="recovery-form-note">
              This records the reported attempt. It does not execute an external retry.
            </p>
          </div>
        </section>
      </div>

      <section className="recovery-panel recovery-history">
        <div className="recovery-panel-heading recovery-history-heading">
          <div className="recovery-heading-icon">
            <ClipboardCheck size={19} />
          </div>
          <div>
            <h2>Recovery History</h2>
            <p>Recovery records retrieved from the backend</p>
          </div>

          <div className="recovery-search">
            <Search size={17} />
            <input
            id="recovery-search"
name="recoverySearch"
aria-label="Search recovery actions"
              placeholder="Search recovery actions..."
              value={searchTerm}
              onChange={e => setSearchTerm(e.target.value)}
            />
          </div>
        </div>

        {loading ? (
          <div className="recovery-empty">Loading recovery records...</div>
        ) : (
          <div className="recovery-table-wrap">
            <table className="recovery-table">
              <thead>
                <tr>
                  <th>Action ID</th>
                  <th>Incident</th>
                  <th>Order</th>
                  <th>Type</th>
                  <th>Attempt</th>
                  <th>Result</th>
                  <th>Verification</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {filteredActions.map(action => {
                  const verificationId =
                    `${action.incident_id}-${action.attempt_number}`;

                  return (
                    <tr key={action.action_id}>
                      <td className="recovery-id">{action.action_id}</td>
                      <td>{action.incident_id}</td>
                      <td>{getOrder(action.incident_id)}</td>
                      <td>{action.action_type}</td>
                      <td>#{action.attempt_number}</td>
                      <td>
                        <span className={`recovery-result ${
                          action.result === "success" ? "result-success" : "result-failed"
                        }`}>
                          {action.result}
                        </span>
                      </td>
                      <td>
                        {action.verified ? (
                          <span className="recovery-verified">
                            <CheckCircle size={15} /> Verified
                          </span>
                        ) : action.result === "success" ? (
                          <button
                            className="recovery-verify-button"
                            disabled={verifyingId === verificationId}
                            onClick={() => verifyRecovery(
                              action.incident_id,
                              action.attempt_number
                            )}
                          >
                            {verifyingId === verificationId
                              ? "Verifying..."
                              : "Verify"}
                          </button>
                        ) : (
                          <span className="recovery-unverified">
                            <XCircle size={15} /> Not verified
                          </span>
                        )}
                      </td>
                      <td>
                        <button
                          className="recovery-view-button"
                          onClick={() => setSelectedAction(action)}
                        >
                          <Eye size={15} /> View
                        </button>
                      </td>
                    </tr>
                  );
                })}

                {filteredActions.length === 0 && (
                  <tr>
                    <td colSpan="8" className="recovery-no-results">
                      No recovery actions found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {selectedAction && (
        <div
          className="recovery-modal-overlay"
          onClick={() => setSelectedAction(null)}
        >
          <div
            className="recovery-modal"
            onClick={e => e.stopPropagation()}
          >
            <div className="recovery-modal-header">
              <div>
                <span>RECOVERY RECORD</span>
                <h2>{selectedAction.action_id}</h2>
              </div>
              <button onClick={() => setSelectedAction(null)}>
                <X size={20} />
              </button>
            </div>

            <div className="recovery-modal-grid">
              <div><span>Incident</span><strong>{selectedAction.incident_id}</strong></div>
              <div><span>Order</span><strong>{getOrder(selectedAction.incident_id)}</strong></div>
              <div><span>Action Type</span><strong>{selectedAction.action_type}</strong></div>
              <div><span>Attempt</span><strong>#{selectedAction.attempt_number}</strong></div>
              <div><span>Automatic</span><strong>{String(selectedAction.automatic)}</strong></div>
              <div><span>Result</span><strong>{selectedAction.result}</strong></div>
              <div><span>Verified</span><strong>{String(selectedAction.verified)}</strong></div>
              <div><span>Recorded At</span><strong>{selectedAction.recorded_at || "N/A"}</strong></div>
              <div className="recovery-modal-wide">
                <span>Idempotency Key</span>
                <strong>{selectedAction.idempotency_key || "N/A"}</strong>
              </div>
              <div className="recovery-modal-wide">
                <span>Notes</span>
                <strong>{selectedAction.notes || "N/A"}</strong>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default Recovery;
