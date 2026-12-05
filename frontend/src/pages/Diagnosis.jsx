
import { useState, useEffect, useCallback } from "react";
import {
  BrainCircuit,
  AlertTriangle,
  Server,
  Activity,
  CheckCircle,
  ArrowRight,
  ShieldAlert,
  Target,
  ClipboardList,
  RefreshCw,
  Clock,
  Sparkles,
} from "lucide-react";
import { getIncidents } from "../services/api";

function Diagnosis() {
  const [incidents, setIncidents] = useState([]);
  const [selectedIncidentId, setSelectedIncidentId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadIncidents = useCallback(async () => {
    try {
      setError("");

      const data = await getIncidents();
      const list = Array.isArray(data)
        ? data
        : data?.incidents || [];

      setIncidents(list);

      setSelectedIncidentId((current) => {
        if (current && list.some((item) => item.incident_id === current)) {
          return current;
        }
        return list[0]?.incident_id || null;
      });
    } catch (err) {
      setError(err.message || "Unable to load incidents.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadIncidents();
    const timer = setInterval(loadIncidents, 10000);
    return () => clearInterval(timer);
  }, [loadIncidents]);

  const selected = incidents.find(
    (item) => item.incident_id === selectedIncidentId
  );

  const evidence = Array.isArray(selected?.evidence)
    ? [...new Set(selected.evidence)]
    : [];

  const confidence = Number(selected?.confidence);
  const hasConfidence =
    selected?.confidence != null && Number.isFinite(confidence);

  const confidencePercent = hasConfidence
    ? Math.min(Math.max(confidence * 100, 0), 100)
    : 0;

  const risk = String(selected?.risk_level || "Unknown").toLowerCase();

  const riskClass = ["high", "critical"].includes(risk)
    ? "high"
    : risk === "medium"
      ? "medium"
      : risk === "low"
        ? "low"
        : "unknown";

  const hasDiagnosis =
    selected &&
    (
      selected.root_cause ||
      selected.recommended_action ||
      hasConfidence ||
      selected.risk_level
    );

  const highRiskCount = incidents.filter((item) =>
    ["high", "critical"].includes(
      String(item.risk_level || "").toLowerCase()
    )
  ).length;

  const resolvedCount = incidents.filter(
    (item) => String(item.status).toLowerCase() === "resolved"
  ).length;

  return (
    <div className="dx-page">
      <header className="dx-header">
        <div>
          <div className="dx-eyebrow">
            <Sparkles size={15} />
            INTELLIGENCE CENTER
          </div>
          <h1>AI Diagnosis</h1>
          <p>
            Automated intelligence for investigating order failures
            and understanding operational risk.
          </p>
        </div>

        <div className="dx-connection">
          <span className="dx-pulse" />
          Backend connected
        </div>
      </header>

      {error && (
        <div className="dx-error">
          <AlertTriangle size={18} />
          {error}
          <button onClick={loadIncidents}>Retry</button>
        </div>
      )}

      <section className="dx-stats">
        <div className="dx-stat">
          <div className="dx-stat-icon purple">
            <BrainCircuit size={21} />
          </div>
          <div>
            <span>Total incidents</span>
            <strong>{incidents.length}</strong>
            <small>Recorded incidents</small>
          </div>
        </div>

        <div className="dx-stat">
          <div className="dx-stat-icon red">
            <ShieldAlert size={21} />
          </div>
          <div>
            <span>High severity</span>
            <strong>{highRiskCount}</strong>
            <small>Requires attention</small>
          </div>
        </div>

        <div className="dx-stat">
          <div className="dx-stat-icon green">
            <CheckCircle size={21} />
          </div>
          <div>
            <span>Resolved</span>
            <strong>{resolvedCount}</strong>
            <small>Successfully resolved</small>
          </div>
        </div>

        <div className="dx-stat">
          <div className="dx-stat-icon blue">
            <Activity size={21} />
          </div>
          <div>
            <span>Diagnosis engine</span>
            <strong className="dx-auto">Automatic AI</strong>
            <small>Backend generated</small>
          </div>
        </div>
      </section>

      {loading && (
        <div className="dx-empty">
          <RefreshCw size={25} className="dx-spin" />
          <h3>Loading incidents</h3>
          <p>Retrieving diagnosis information from the backend.</p>
        </div>
      )}

      {!loading && incidents.length === 0 && !error && (
        <div className="dx-empty">
          <BrainCircuit size={30} />
          <h3>No incidents found</h3>
          <p>Incidents will appear here when reported by the backend.</p>
        </div>
      )}

      {!loading && incidents.length > 0 && (
        <div className="dx-workspace">
          <aside className="dx-explorer">
            <div className="dx-explorer-heading">
              <div>
                <h2>Incident Explorer</h2>
                <p>Select an incident to investigate</p>
              </div>
              <span className="dx-count">{incidents.length}</span>
            </div>

            <div className="dx-incident-list">
              {incidents.map((incident) => {
                const active =
                  selectedIncidentId === incident.incident_id;

                return (
                  <button
                    key={incident.incident_id}
                    className={`dx-incident ${active ? "active" : ""}`}
                    onClick={() =>
                      setSelectedIncidentId(incident.incident_id)
                    }
                  >
                    <div className="dx-incident-top">
                      <strong>{incident.incident_id}</strong>
                      <ArrowRight size={16} />
                    </div>

                    <span className="dx-failure">
                      {String(
                        incident.failure_type || "Unknown failure"
                      ).replaceAll("_", " ")}
                    </span>

                    <div className="dx-incident-bottom">
                      <span>
                        <Server size={13} />
                        {incident.failing_service || "Unknown service"}
                      </span>
                      <small className={String(
                        incident.status || "unknown"
                      ).toLowerCase()}>
                        {incident.status || "Unknown"}
                      </small>
                    </div>
                  </button>
                );
              })}
            </div>

            <div className="dx-explorer-note">
              <Activity size={15} />
              <span>Incident data refreshes automatically.</span>
            </div>
          </aside>

          {selected && (
            <main className="dx-report">
              <div className="dx-report-header">
                <div className="dx-report-title">
                  <div className="dx-brain">
                    <BrainCircuit size={25} />
                  </div>
                  <div>
                    <span>AI ANALYSIS REPORT</span>
                    <h2>{selected.incident_id}</h2>
                    <p>Order {selected.order_id || "Not available"}</p>
                  </div>
                </div>

                <div className="dx-generated">
                  <span />
                  Automatic diagnosis
                </div>
              </div>

              <div className="dx-metadata">
                <div>
                  <span>Failure type</span>
                  <strong>
                    {String(selected.failure_type || "Unknown").replaceAll("_", " ")}
                  </strong>
                </div>
                <div>
                  <span>Service</span>
                  <strong>{selected.failing_service || "Unknown"}</strong>
                </div>
                <div>
                  <span>Current status</span>
                  <strong>{selected.status || "Unknown"}</strong>
                </div>
              </div>

              {!hasDiagnosis ? (
                <div className="dx-waiting">
                  <Clock size={25} />
                  <h3>Diagnosis not available yet</h3>
                  <p>
                    The incident exists, but the backend has not supplied
                    diagnosis details.
                  </p>
                </div>
              ) : (
                <>
                  <section className="dx-root">
                    <div className="dx-section-title">
                      <div className="dx-section-icon purple">
                        <Target size={19} />
                      </div>
                      <div>
                        <h3>Root Cause Analysis</h3>
                        <p>Why this incident happened</p>
                      </div>
                      <span className="dx-ai-label">AI INSIGHT</span>
                    </div>

                    <p className="dx-root-text">
                      {selected.root_cause || "Root cause not available."}
                    </p>
                  </section>

                  <div className="dx-analysis-grid">
                    <section className="dx-analysis-card">
                      <div className="dx-section-title">
                        <div className="dx-section-icon blue">
                          <BrainCircuit size={18} />
                        </div>
                        <div>
                          <h3>AI Confidence</h3>
                          <p>Diagnosis confidence score</p>
                        </div>
                      </div>

                      <div className="dx-confidence-number">
                        <strong>
                          {hasConfidence ? confidence.toFixed(2) : "N/A"}
                        </strong>
                        {hasConfidence && (
                          <span>{confidencePercent.toFixed(0)}%</span>
                        )}
                      </div>

                      <div className="dx-progress">
                        <div
                          style={{ width: `${confidencePercent}%` }}
                        />
                      </div>
                    </section>

                    <section className="dx-analysis-card">
                      <div className="dx-section-title">
                        <div className="dx-section-icon orange">
                          <ShieldAlert size={18} />
                        </div>
                        <div>
                          <h3>Risk Assessment</h3>
                          <p>Operational risk level</p>
                        </div>
                      </div>

                      <div className="dx-risk">
                        <span className={`dx-risk-dot ${riskClass}`} />
                        <strong className={riskClass}>
                          {selected.risk_level || "Unknown"}
                        </strong>
                      </div>
                      <p className="dx-risk-caption">
                        Backend-assigned risk classification
                      </p>
                    </section>
                  </div>

                  <section className="dx-recommendation">
                    <div className="dx-section-title">
                      <div className="dx-section-icon green">
                        <CheckCircle size={19} />
                      </div>
                      <div>
                        <h3>Recommended Action</h3>
                        <p>Suggested next operational step</p>
                      </div>
                    </div>

                    <p>
                      {selected.recommended_action ||
                        "No recommendation available."}
                    </p>
                  </section>

                  <section className="dx-evidence">
                    <div className="dx-section-title">
                      <div className="dx-section-icon blue">
                        <ClipboardList size={19} />
                      </div>
                      <div>
                        <h3>Evidence & Signals</h3>
                        <p>Supporting diagnostic information</p>
                      </div>
                      <span className="dx-count">{evidence.length}</span>
                    </div>

                    {evidence.length > 0 ? (
                      <ul>
                        {evidence.map((item, index) => (
                          <li key={`${index}-${String(item)}`}>
                            <CheckCircle size={15} />
                            {String(item)}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="dx-no-evidence">
                        No additional evidence supplied by the backend.
                      </p>
                    )}
                  </section>
                </>
              )}

              <footer className="dx-footer">
                <Activity size={15} />
                Automatically generated by the backend · Read-only report
              </footer>
            </main>
          )}
        </div>
      )}
    </div>
  );
}

export default Diagnosis;
