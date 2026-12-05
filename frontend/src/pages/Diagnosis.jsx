
import { useState, useEffect } from "react";
import {
  BrainCircuit,
  AlertTriangle,
  Server,
  Activity,
  CheckCircle,
  ArrowRight,
} from "lucide-react";
import { getIncidents } from "../services/api";

function Diagnosis() {
  const [incidents, setIncidents] = useState([]);
  const [selectedIncident, setSelectedIncident] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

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
  }

  useEffect(() => {
    loadIncidents();
  }, []);

  const hasDiagnosis = selectedIncident && (
    selectedIncident.root_cause ||
    selectedIncident.recommended_action ||
    selectedIncident.confidence != null
  );

  const evidence = Array.isArray(selectedIncident?.evidence)
    ? selectedIncident.evidence
    : [];

  return (
    <div className="dashboard-content diagnosis-page">
      <div className="page-heading">
        <div>
          <h1>AI Diagnosis Center</h1>
          <p>
            View automatically generated AI diagnoses for order failures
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
            <h2>
              {selectedIncident
                ? selectedIncident.incident_id
                : "--"}
            </h2>
          </div>
        </div>

        <div className="diagnosis-stat">
          <CheckCircle size={25} />
          <div>
            <span>Diagnosis Mode</span>
            <h2>Automatic AI</h2>
          </div>
        </div>
      </div>

      {loading && <p>Loading incidents...</p>}

      {error && (
        <p style={{ color: "red", margin: "12px 0" }}>
          {error}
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
              Select an incident to view its diagnosis
            </p>

            {incidents.map((incident) => (
              <button
                key={incident.incident_id}
                className={`incident-option ${
                  selectedIncident?.incident_id === incident.incident_id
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

              {!hasDiagnosis ? (
                <div className="diagnosis-detail">
                  <p>
                    Waiting for automatic diagnosis
                  </p>
                  <p>
                    The AI pipeline has not generated diagnosis details
                    for this incident yet.
                  </p>
                </div>
              ) : (
                <>
                  <div className="diagnosis-detail">
                    <h3>
                      <AlertTriangle size={17} /> Root Cause
                    </h3>
                    <textarea
                      value={selectedIncident.root_cause || ""}
                      readOnly
                      rows={3}
                      style={{ width: "100%", padding: "10px" }}
                    />
                  </div>

                  <div className="diagnosis-detail">
                    <h3>AI Confidence (0 to 1)</h3>
                    <input
                      type="text"
                      value={
                        selectedIncident.confidence != null
                          ? selectedIncident.confidence
                          : "Not available"
                      }
                      readOnly
                      style={{ width: "100%", padding: "10px" }}
                    />
                  </div>

                  <div className="diagnosis-detail">
                    <h3>Risk Level</h3>
                    <input
                      type="text"
                      value={selectedIncident.risk_level || "Not available"}
                      readOnly
                      style={{ width: "100%", padding: "10px" }}
                    />
                  </div>

                  <div className="diagnosis-detail recommendation">
                    <h3>
                      <CheckCircle size={17} /> Recommended Action
                    </h3>
                    <textarea
                      value={selectedIncident.recommended_action || ""}
                      readOnly
                      rows={3}
                      style={{ width: "100%", padding: "10px" }}
                    />
                  </div>

                  <div className="diagnosis-detail">
                    <h3>Evidence</h3>
                    <textarea
                      value={
                        evidence.length > 0
                          ? evidence.join("\n")
                          : "No evidence available"
                      }
                      readOnly
                      rows={4}
                      style={{ width: "100%", padding: "10px" }}
                    />
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default Diagnosis;
