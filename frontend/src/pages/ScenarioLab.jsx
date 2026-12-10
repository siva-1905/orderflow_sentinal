
import { useEffect, useState } from "react";

const API_BASE = "http://127.0.0.1:8000";

const STAGES = [
  "events",
  "detection",
  "diagnosis",
  "routing",
  "recovery",
  "verification",
];

async function readResponse(response) {
  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(
      data.detail || data.error || `Request failed (${response.status})`
    );
  }

  return data;
}

function formatLabel(value = "") {
  return value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function ScenarioLab() {
  const [scenarios, setScenarios] = useState([]);
  const [loadingScenarios, setLoadingScenarios] = useState(true);
  const [runningName, setRunningName] = useState(null);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    let mounted = true;

    async function loadScenarios() {
      try {
        setLoadingScenarios(true);

        const response = await fetch(`${API_BASE}/scenarios`);
        const data = await readResponse(response);

        if (mounted) {
          setScenarios(Array.isArray(data) ? data : []);
          setError("");
        }
      } catch (err) {
        if (mounted) {
          setError(`Unable to load scenarios: ${err.message}`);
        }
      } finally {
        if (mounted) setLoadingScenarios(false);
      }
    }

    loadScenarios();

    return () => {
      mounted = false;
    };
  }, []);

  async function runScenario(name) {
    if (runningName) return;

    setRunningName(name);
    setResult(null);
    setError("");

    try {
      const response = await fetch(
        `${API_BASE}/scenarios/${encodeURIComponent(name)}/run`,
        { method: "POST" }
      );

      const data = await readResponse(response);

      setResult(data);

      setHistory((previous) => [
        {
          ...data,
          historyKey: `${data.run_id}-${Date.now()}`,
          completedAt: new Date().toLocaleString(),
        },
        ...previous,
      ]);
    } catch (err) {
      setError(`Scenario execution failed: ${err.message}`);
    } finally {
      setRunningName(null);
    }
  }

  function stageStatus(stageName) {
    return result?.stages?.find(
      (item) => item.stage === stageName
    );
  }

  return (
    <div className="page-container scenario-page">

      <div className="page-heading">
        <div>
          <p className="eyebrow">LIVE SIMULATION CENTER</p>
          <h1>Scenario Lab</h1>
          <p>
            Simulate real-world order failures and monitor
            automated diagnosis and recovery.
          </p>
        </div>

        <span className="live-indicator">
          <span />
          Scenario Engine
        </span>
      </div>

      {error && (
        <div className="error-banner" role="alert">
          {error}
        </div>
      )}

      {/* SCENARIO BUTTONS */}

      <section className="panel scenario-panel">
        <div className="panel-heading">
          <div>
            <h2>Available Scenarios</h2>
            <p>
              Select a scenario to execute a live simulation.
            </p>
          </div>

          <span className="panel-tag">
            {scenarios.length} SCENARIOS
          </span>
        </div>

        {loadingScenarios ? (
          <p className="empty-message">
            Loading available scenarios...
          </p>
        ) : scenarios.length === 0 ? (
          <p className="empty-message">
            No scenarios available from the backend.
          </p>
        ) : (
          <div className="scenario-grid">
            {scenarios.map((scenario) => {
              const isRunning = runningName === scenario.name;
              const isDisabled = Boolean(runningName);

              return (
                <div
                  className={`scenario-card ${
                    isRunning ? "scenario-running" : ""
                  }`}
                  key={scenario.name}
                >
                  <div className="scenario-card-top">
                    <div className="scenario-icon">
                      ◈
                    </div>

                    <span className="scenario-type">
                      SIMULATION
                    </span>
                  </div>

                  <h3>{scenario.label}</h3>

                  <p className="scenario-description">
                    {formatLabel(scenario.name)}
                  </p>

                  <button
                    className="scenario-run-button"
                    onClick={() => runScenario(scenario.name)}
                    disabled={isDisabled}
                  >
                    {isRunning ? (
                      <>
                        <span className="loading-spinner" />
                        Running...
                      </>
                    ) : (
                      "Run Scenario →"
                    )}
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* EXECUTION STAGES */}

      <section className="panel scenario-panel">
        <div className="panel-heading">
          <div>
            <h2>Execution Pipeline</h2>
            <p>
              Track the progress of the selected scenario.
            </p>
          </div>

          <span className="panel-tag">
            6 STAGES
          </span>
        </div>

        {!result ? (
          <div className="scenario-empty">
            <div className="scenario-empty-icon">⌁</div>
            <h3>Waiting for simulation</h3>
            <p>
              Run a scenario to see its events, detection,
              diagnosis, routing, recovery and verification.
            </p>
          </div>
        ) : (
          <>
            <div className="stage-strip">
              {STAGES.map((stage, index) => {
                const item = stageStatus(stage);

                return (
                  <div
                    className={`stage-item ${
                      item?.status || "not-started"
                    }`}
                    key={stage}
                  >
                    <div className="stage-number">
                      {item?.status === "ok"
                        ? "✓"
                        : index + 1}
                    </div>

                    <span>{formatLabel(stage)}</span>

                    <small>
                      {item?.status
                        ? formatLabel(item.status)
                        : "Not run"}
                    </small>
                  </div>
                );
              })}
            </div>

            <div className="stage-details">
              {STAGES.map((stage) => {
                const item = stageStatus(stage);

                if (!item) return null;

                return (
                  <div className="stage-detail-row" key={stage}>
                    <div>
                      <strong>{formatLabel(stage)}</strong>
                      <p>{item.summary || "No details provided."}</p>
                    </div>

                    <span className={`stage-status ${item.status}`}>
                      {formatLabel(item.status)}
                    </span>
                  </div>
                );
              })}
            </div>
          </>
        )}
      </section>

      {/* LATEST RESULT */}

      {result && (
        <section className="panel scenario-panel">
          <div className="panel-heading">
            <div>
              <h2>Latest Execution Result</h2>
              <p>Simulation response from the backend.</p>
            </div>

            <span className="panel-tag">RESULT</span>
          </div>

          <div className="scenario-result-grid">
            <div className="result-box">
              <span>Run ID</span>
              <strong>{result.run_id || "—"}</strong>
            </div>

            <div className="result-box">
              <span>Order ID</span>
              <strong>{result.order_id || "—"}</strong>
            </div>

            <div className="result-box">
              <span>Incident ID</span>
              <strong>{result.incident_id || "—"}</strong>
            </div>

            <div className="result-box">
              <span>Duration</span>
              <strong>
                {result.duration_ms ?? "—"} ms
              </strong>
            </div>
          </div>

          <div className="result-status-row">
            <div>
              <span>Final Status</span>
              <strong className="final-status">
                {formatLabel(result.final_status || "unknown")}
              </strong>
            </div>

            <div>
              <span>Human Approval</span>
              <strong className={result.needs_human ? "needs-human" : "no-human"}>
                {result.needs_human ? "Required" : "Not required"}
              </strong>
            </div>
          </div>

          {result.needs_human && (
            <p className="human-notice">
              Human approval is required. Open the existing
              incident page to review and approve this case.
            </p>
          )}
        </section>
      )}

      {/* RUN HISTORY */}

      <section className="panel scenario-panel">
        <div className="panel-heading">
          <div>
            <h2>Run History</h2>
            <p>Previous simulations during this page session.</p>
          </div>

          <span className="panel-tag">
            {history.length} RUNS
          </span>
        </div>

        {history.length === 0 ? (
          <p className="empty-message">
            No simulations executed yet.
          </p>
        ) : (
          <div className="orders-table-scroll">
            <table className="orders-table scenario-history-table">
              <thead>
                <tr>
                  <th>RUN ID</th>
                  <th>SCENARIO</th>
                  <th>ORDER ID</th>
                  <th>FINAL STATUS</th>
                  <th>DURATION</th>
                  <th>TIME</th>
                </tr>
              </thead>

              <tbody>
                {history.map((run) => (
                  <tr key={run.historyKey}>
                    <td className="order-id">
                      {run.run_id || "—"}
                    </td>
                    <td>{formatLabel(run.scenario)}</td>
                    <td>{run.order_id || "—"}</td>
                    <td>{formatLabel(run.final_status || "unknown")}</td>
                    <td>{run.duration_ms ?? "—"} ms</td>
                    <td>{run.completedAt}</td>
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

export default ScenarioLab;
