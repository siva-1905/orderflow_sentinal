
import { useState, useEffect } from "react";
import {
  BrainCircuit,
  AlertTriangle,
  Server,
  Activity,
  CheckCircle,
  ArrowRight,
  Loader2,
} from "lucide-react";
import { getIncidents } from "../services/api";

function Diagnosis() {
  const [incidents, setIncidents] = useState([]);
  const [selectedIncident, setSelectedIncident] = useState(null);
  const [rootCause, setRootCause] = useState("");
  const [confidence, setConfidence] = useState("0.90");
  const [riskLevel, setRiskLevel] = useState("medium");
  const [recommendedAction, setRecommendedAction] = useState("");
  const [evidence, setEvidence] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  async function loadIncidents() {
    try {
      setLoading(true);
      setError("");

      const data = await getIncidents();
      setIncidents(data);

      if (data.length > 0) {
        selectIncident(data[0]);
      } else {
        setSelectedIncident(null);
      }
    } catch (err) {
      setError(err.message || "Unable to load incidents.");
    } finally {
      setLoading(false);
    }
  }

  function selectIncident(incident) {
    setSelectedIncident(incident);
    setRootCause(incident.root_cause || "");
    setConfidence(
      incident.confidence != null
        ? String(incident.confidence)
        : "0.90"
    );
    setRiskLevel(incident.risk_level || "medium");
    setRecommendedAction(incident.recommended_action || "");
    setEvidence((incident.evidence || []).join("\n"));
    setMessage("");
    setError("");
  }

  useEffect(() => {
    loadIncidents();
  }, []);

  async function submitDiagnosis(event) {
    event.preventDefault();

    if (!selectedIncident) return;

    try {
      setSubmitting(true);
      setError("");
      setMessage("");

      const payload = {
        root_cause: rootCause.trim(),
        confidence: Number(confidence),
        risk_level: riskLevel,
        recommended_action: recommendedAction.trim(),
        evidence: evidence
          .split("\n")
          .map((item) => item.trim())
          .filter(Boolean),
      };

      const response = await fetch(
        `http://127.0.0.1:8000/incidents/${selectedIncident.incident_id}/diagnosis`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(payload),
        }
      );

      const result = await response.json();

      if (!response.ok) {
        throw new Error(
          result.detail?.message ||
          result.detail ||
          "Diagnosis submission failed."
        );
      }

      setMessage("Diagnosis submitted successfully!");

      setIncidents((previous) =>
        previous.map((incident) =>
          incident.incident_id === result.incident_id
            ? result
            : incident
        )
      );

      setSelectedIncident(result);
    } catch (err) {
      setError(err.message || "Unable to submit diagnosis.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="dashboard-content diagnosis-page">
      <div className="page-heading">
        <div>
          <h1>AI Diagnosis Center</h1>
          <p>
            Investigate order failures and submit diagnosis
            to the backend
          </p>
        </div>

        <div className="diagnosis-status">
          <Activity size={17} />
          Backend Connected
        </div>
      </div>

      <div className="diagnosis-summary">
        <div className="diagnosis-stat">
          <BrainCircuit size={25} />
          <div>
            <span>Total Incidents</span>
            <h2>{incidents.length}</h2>
          </div>
        </div>

        <div className="diagnosis-stat">
          <AlertTriangle size={25} />
          <div>
            <span>Selected Incident</span>
            <h2>{selectedIncident ? selectedIncident.incident_id : "--"}</h2>
          </div>
        </div>

        <div className="diagnosis-stat">
          <CheckCircle size={25} />
          <div>
            <span>Diagnosis Mode</span>
            <h2>Live API</h2>
          </div>
        </div>
      </div>

      {loading && <p>Loading incidents...</p>}

      {error && (
        <p style={{ color: "red", margin: "12px 0" }}>
          {error}
        </p>
      )}

      {message && (
        <p style={{ color: "green", margin: "12px 0" }}>
          {message}
        </p>
      )}

      {!loading && incidents.length === 0 && !error && (
        <p>No incidents found. Seed the backend to add sample incidents.</p>
      )}

      {!loading && incidents.length > 0 && (
        <div className="diagnosis-layout">
          <div className="incident-list-card">
            <h2>Backend Incidents</h2>
            <p className="section-subtitle">
              Select an incident to investigate
            </p>

            {incidents.map((incident) => (
              <button
                key={incident.incident_id}
                className={`incident-option ${selectedIncident?.incident_id === incident.incident_id
                    ? "selected"
                    : ""
                  }`}
                onClick={() => selectIncident(incident)}
              >
                <div className="incident-icon orange">
                  <AlertTriangle size={20} />
                </div>

                <div className="incident-option-text">
                  <strong>{incident.incident_id}</strong>
                  <span>{incident.failure_type}</span>
                  <span>Status: {incident.status}</span>
                </div>

                <ArrowRight size={17} />
              </button>
            ))}
          </div>

          {selectedIncident && (
            <div className="diagnosis-result-card">
              <div className="result-heading">
                <div className="result-icon">
                  <BrainCircuit size={25} />
                </div>

                <div>
                  <span>INCIDENT DIAGNOSIS</span>
                  <h2>{selectedIncident.incident_id}</h2>
                </div>
              </div>

              <div className="diagnosis-detail">
                <h3>
                  <Server size={17} /> Incident Information
                </h3>
                <p><strong>Order:</strong> {selectedIncident.order_id}</p>
                <p><strong>Failure:</strong> {selectedIncident.failure_type}</p>
                <p><strong>Service:</strong> {selectedIncident.failing_service}</p>
                <p><strong>Status:</strong> {selectedIncident.status}</p>
              </div>

              <form onSubmit={submitDiagnosis}>
                <div className="diagnosis-detail">
                  <h3>
                    <AlertTriangle size={17} /> <label htmlFor="root-cause">Root Cause</label>
                  </h3>
                  <textarea
                    id="root-cause"
                    name="rootCause"
                    value={rootCause}
                    onChange={(e) => setRootCause(e.target.value)}
                    placeholder="Enter the identified root cause"
                    required
                    rows={3}
                    style={{ width: "100%", padding: "10px" }}
                  />
                </div>

                <div className="diagnosis-detail">
                  <h3>
                    <label htmlFor="ai-confidence">AI Confidence (0 to 1)</label>
                  </h3>
                  <input
                    id="ai-confidence"
                    name="confidence"
                    type="number"
                    min="0"
                    max="1"
                    step="0.01"
                    value={confidence}
                    onChange={(e) => setConfidence(e.target.value)}
                    required
                    style={{ width: "100%", padding: "10px" }}
                  />
                </div>

                <div className="diagnosis-detail">
                  <h3>
                    <label htmlFor="risk-level">Risk Level</label>
                  </h3>
                  <select
                    id="risk-level"
                    name="riskLevel"
                    value={riskLevel}
                    onChange={(e) => setRiskLevel(e.target.value)}
                    style={{ width: "100%", padding: "10px" }}
                  >
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                  </select>
                </div>

                <div className="diagnosis-detail recommendation">
                  <h3>
                    <CheckCircle size={17} /> <label htmlFor="recommended-action">Recommended Action</label>
                  </h3>
                  <textarea
                    id="recommended-action"
                    name="recommendedAction"
                    value={recommendedAction}
                    onChange={(e) =>
                      setRecommendedAction(e.target.value)
                    }
                    placeholder="Enter recommended recovery action"
                    required
                    rows={3}
                    style={{ width: "100%", padding: "10px" }}
                  />
                </div>

                <div className="diagnosis-detail">
                  <h3>
                    <label htmlFor="evidence">Evidence (one item per line)</label>
                  </h3>
                  <textarea
                    id="evidence"
                    name="evidence"
                    value={evidence}
                    onChange={(e) => setEvidence(e.target.value)}
                    placeholder="Enter supporting evidence"
                    rows={4}
                    style={{ width: "100%", padding: "10px" }}
                  />
                </div>

                <button
                  type="submit"
                  className="modal-action"
                  disabled={submitting}
                >
                  {submitting ? (
                    <>
                      <Loader2 size={16} /> Submitting...
                    </>
                  ) : (
                    "Submit Diagnosis"
                  )}
                </button>
              </form>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default Diagnosis;
