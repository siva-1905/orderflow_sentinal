import { useEffect, useState } from "react";
import { getResolutions } from "../services/api";

function Resolutions() {
  const [resolutions, setResolutions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    async function loadResolutions() {
      try {
        const data = await getResolutions();
        setResolutions(data);
      } catch (err) {
        setError(err.message || "Failed to load resolutions");
      } finally {
        setLoading(false);
      }
    }

    loadResolutions();
  }, []);

  return (
    <div className="dashboard-content">
      <div className="page-heading">
        <h1>Resolutions</h1>
        <p>Reusable recovery actions from recorded incidents.</p>
      </div>

      {loading && <p>Loading resolutions...</p>}
      {error && <p role="alert">{error}</p>}

      {!loading && !error && resolutions.length === 0 && (
        <p>No resolutions found.</p>
      )}

      {!loading && !error && resolutions.length > 0 && (
        <div className="orders-table-card">
          <div className="table-scroll">
            <table className="orders-table">
              <thead>
                <tr>
                  <th>Failure Type</th>
                  <th>Failing Service</th>
                  <th>Action Type</th>
                  <th>Notes</th>
                  <th>Source Incident</th>
                  <th>Times Used</th>
                </tr>
              </thead>
              <tbody>
                {resolutions.map((resolution, index) => (
                  <tr key={`${resolution.source_incident_id}-${index}`}>
                    <td>{resolution.failure_type || "—"}</td>
                    <td>{resolution.failing_service || "—"}</td>
                    <td>{resolution.action_type || "—"}</td>
                    <td>{resolution.notes || "—"}</td>
                    <td>{resolution.source_incident_id || "—"}</td>
                    <td>{resolution.times_used ?? 0}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

export default Resolutions;