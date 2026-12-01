
import { useState } from "react";
import {
  BrainCircuit,
  Clock,
  AlertTriangle,
  Server,
  Activity,
  CheckCircle,
  ArrowRight
} from "lucide-react";

const incidents = [
  {
    id: 1,
    code: "HTTP 504",
    title: "API Timeout",
    description: "API did not respond within the expected time.",
    cause: "Provisioning API Gateway may be overloaded or unavailable.",
    recommendation: "Verify order state and idempotency, then retry with exponential backoff.",
    decision: "Controlled Automatic Retry",
    confidence: "96%",
    severity: "High",
    color: "red"
  },
  {
    id: 2,
    code: "HTTP 500",
    title: "Internal Server Error",
    description: "The server encountered an unexpected error.",
    cause: "An internal application error may have occurred in the service.",
    recommendation: "Inspect server logs and escalate if the error continues.",
    decision: "Retry with monitoring",
    confidence: "91%",
    severity: "High",
    color: "red"
  },
  {
    id: 3,
    code: "HTTP 429",
    title: "Rate Limiting",
    description: "Too many requests were sent to the API.",
    cause: "The API request limit may have been exceeded.",
    recommendation: "Respect Retry-After if provided and apply exponential backoff.",
    decision: "Delayed Retry",
    confidence: "94%",
    severity: "Medium",
    color: "orange"
  },
  {
    id: 4,
    code: "QUEUE",
    title: "Queue Backlog",
    description: "Orders are waiting too long in the processing queue.",
    cause: "Queue consumers may be slow or unavailable.",
    recommendation: "Check queue depth and consumer health before retrying.",
    decision: "Monitor and Recover",
    confidence: "89%",
    severity: "Medium",
    color: "orange"
  },
  {
    id: 5,
    code: "CALLBACK",
    title: "Missing Callback",
    description: "Expected callback was not received.",
    cause: "Callback delivery may have failed or been delayed.",
    recommendation: "Verify order status with the source service before taking action.",
    decision: "Verify Before Retry",
    confidence: "87%",
    severity: "Medium",
    color: "orange"
  },
  {
    id: 6,
    code: "ADDRESS",
    title: "Address Validation Failure",
    description: "Customer address validation was unsuccessful.",
    cause: "Address details may be incomplete or invalid.",
    recommendation: "Request address correction and send the order for human review.",
    decision: "Human Escalation",
    confidence: "98%",
    severity: "High",
    color: "red"
  }
];

function Diagnosis() {
  const [selectedIncident, setSelectedIncident] = useState(incidents[0]);

  return (
    <div className="dashboard-content diagnosis-page">

      <div className="page-heading">
        <div>
          <h1>AI Diagnosis Center</h1>
          <p>Investigate order failures and review recommended recovery actions</p>
        </div>
        <div className="diagnosis-status">
          <Activity size={17} />
          Diagnosis Engine Ready
        </div>
      </div>

      <div className="diagnosis-summary">
        <div className="diagnosis-stat">
          <BrainCircuit size={25} />
          <div>
            <span>Failure Scenarios</span>
            <h2>06</h2>
          </div>
        </div>

        <div className="diagnosis-stat">
          <AlertTriangle size={25} />
          <div>
            <span>Incident Types</span>
            <h2>06</h2>
          </div>
        </div>

        <div className="diagnosis-stat">
          <CheckCircle size={25} />
          <div>
            <span>Diagnosis Mode</span>
            <h2>Demo</h2>
          </div>
        </div>
      </div>

      <div className="diagnosis-layout">

        <div className="incident-list-card">
          <h2>Detected Failure Types</h2>
          <p className="section-subtitle">Select a failure to investigate</p>

          {incidents.map((incident) => (
            <button
              key={incident.id}
              className={`incident-option ${
                selectedIncident.id === incident.id ? "selected" : ""
              }`}
              onClick={() => setSelectedIncident(incident)}
            >
              <div className={`incident-icon ${incident.color}`}>
                <AlertTriangle size={20} />
              </div>

              <div className="incident-option-text">
                <strong>{incident.title}</strong>
                <span>{incident.code}</span>
              </div>

              <ArrowRight size={17} />
            </button>
          ))}
        </div>

        <div className="diagnosis-result-card">
          <div className="result-heading">
            <div className="result-icon">
              <BrainCircuit size={25} />
            </div>
            <div>
              <span>AI ANALYSIS</span>
              <h2>{selectedIncident.title}</h2>
            </div>
          </div>

          <div className="incident-code">
            {selectedIncident.code}
          </div>

          <div className="diagnosis-detail">
            <h3><AlertTriangle size={17} /> Failure Description</h3>
            <p>{selectedIncident.description}</p>
          </div>

          <div className="diagnosis-detail">
            <h3><Server size={17} /> Probable Root Cause</h3>
            <p>{selectedIncident.cause}</p>
          </div>

          <div className="confidence-panel">
            <div>
              <span>AI Confidence</span>
              <strong>{selectedIncident.confidence}</strong>
            </div>
            <div className="confidence-track">
              <div style={{ width: selectedIncident.confidence }} />
            </div>
          </div>

          <div className="diagnosis-detail recommendation">
            <h3><CheckCircle size={17} /> Recommended Action</h3>
            <p>{selectedIncident.recommendation}</p>
          </div>

          <div className="decision-panel">
            <div>
              <span>Recovery Decision</span>
              <h3>{selectedIncident.decision}</h3>
            </div>
            <span className={`severity ${selectedIncident.color}`}>
              {selectedIncident.severity} Priority
            </span>
          </div>

          <div className="demo-note">
            <Clock size={16} />
            Simulated AI analysis for project demonstration
          </div>
        </div>

      </div>
    </div>
  );
}

export default Diagnosis;
