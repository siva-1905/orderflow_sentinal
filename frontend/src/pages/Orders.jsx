
import { useState } from "react";
import { Search, Eye } from "lucide-react";

const ordersData = [
  { id: "ORD-1021", customer: "Arun Kumar", product: "Broadband 100 Mbps", stage: "Completed", status: "Success", time: "10:30 AM" },
  { id: "ORD-1022", customer: "Priya Sharma", product: "Broadband 200 Mbps", stage: "Payment", status: "Success", time: "10:42 AM" },
  { id: "ORD-1023", customer: "Rahul Verma", product: "Broadband 150 Mbps", stage: "Inventory", status: "Processing", time: "10:55 AM" },
  { id: "ORD-1024", customer: "Sneha Reddy", product: "Broadband 300 Mbps", stage: "Provisioning", status: "Processing", time: "11:05 AM" },
  { id: "ORD-1025", customer: "Vikram Singh", product: "Broadband 200 Mbps", stage: "Provisioning API", status: "Failed", time: "11:15 AM" },
];

function Orders() {
  const [search, setSearch] = useState("");
  const [selectedOrder, setSelectedOrder] = useState(null);

  const filteredOrders = ordersData.filter((order) =>
    `${order.id} ${order.customer} ${order.status}`
      .toLowerCase()
      .includes(search.toLowerCase())
  );

  return (
    <div className="dashboard-content">
      <div className="page-heading">
        <div>
          <h1>Orders Management</h1>
          <p>Monitor and track all customer orders</p>
          <p><strong>Sample data</strong> — Demonstration orders, not live backend records.</p>
        </div>
      </div>

      <div className="orders-summary">
        <div className="order-summary-card">
          <span>Total Orders</span>
          <h2>1,284</h2>
        </div>
        <div className="order-summary-card">
          <span>Successful</span>
          <h2 className="green-text">1,245</h2>
        </div>
        <div className="order-summary-card">
          <span>Processing</span>
          <h2 className="blue-text">27</h2>
        </div>
        <div className="order-summary-card">
          <span>Failed</span>
          <h2 className="red-text">12</h2>
        </div>
      </div>

      <div className="orders-table-card">
        <div className="table-header">
          <div>
            <h2>Recent Orders</h2>
            <p>Track order processing status</p>
          </div>

          <div className="orders-search">
  <Search size={18} />
  <label htmlFor="order-search">Search orders</label>
  <input
    id="order-search"
    name="orderSearch"
    type="text"
    placeholder="Search orders..."
    value={search}
    onChange={(e) => setSearch(e.target.value)}
  />
</div>
        </div>

        <div className="table-scroll">
          <table className="orders-table">
            <thead>
              <tr>
                <th>Order ID</th>
                <th>Customer</th>
                <th>Product</th>
                <th>Current Stage</th>
                <th>Status</th>
                <th>Last Updated</th>
                <th>Action</th>
              </tr>
            </thead>

            <tbody>
              {filteredOrders.map((order) => (
                <tr key={order.id}>
                  <td className="order-id">{order.id}</td>
                  <td>{order.customer}</td>
                  <td>{order.product}</td>
                  <td>{order.stage}</td>
                  <td>
                    <span className={`order-status ${order.status.toLowerCase()}`}>
                      {order.status}
                    </span>
                  </td>
                  <td>{order.time}</td>
                  <td>
                    <button
                      className="view-button"
                      onClick={() => setSelectedOrder(order)}
                    >
                      <Eye size={16} />
                      View
                    </button>
                  </td>
                </tr>
              ))}

              {filteredOrders.length === 0 && (
                <tr>
                  <td colSpan="7" className="empty-orders">
                    No matching orders found.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* ORDER DETAILS POPUP */}
      {selectedOrder && (
        <div
          className="modal-overlay"
          onClick={() => setSelectedOrder(null)}
        >
          <div
            className="order-modal"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-header">
              <div>
                <h2>Order Details</h2>
                <p>{selectedOrder.id}</p>
              </div>

              <button
                className="modal-close"
                onClick={() => setSelectedOrder(null)}
              >
                ×
              </button>
            </div>

            <div className="modal-details">
              <p><strong>Customer:</strong> {selectedOrder.customer}</p>
              <p><strong>Product:</strong> {selectedOrder.product}</p>
              <p><strong>Current Stage:</strong> {selectedOrder.stage}</p>
              <p>
                <strong>Status:</strong>{" "}
                <span className={`order-status ${selectedOrder.status.toLowerCase()}`}>
                  {selectedOrder.status}
                </span>
              </p>
              <p><strong>Last Updated:</strong> {selectedOrder.time}</p>

              {selectedOrder.id === "ORD-1025" && (
                <>
                  <div className="failure-details">
                    <h3>API Failure Detected</h3>
                    <p><strong>Service:</strong> Provisioning API</p>
                    <p><strong>Error:</strong> HTTP 504 Gateway Timeout</p>
                    <p><strong>Impact:</strong> Order provisioning delayed</p>
                  </div>

                  <div className="ai-diagnosis-card">
                    <div className="ai-title">
                      <span>🧠 AI Diagnosis</span>
                      <span className="ai-badge">Demo Analysis</span>
                    </div>

                    <h4>Probable Root Cause</h4>
                    <p>
                      Provisioning API Gateway timeout. The service did not
                      respond within the expected time.
                    </p>

                    <h4>Recommended Action</h4>
                    <p>
                      Verify order state and idempotency, then retry with
                      exponential backoff.
                    </p>

                    <h4>Recovery Decision</h4>
                    <span className="recovery-badge">
                      Controlled Automatic Retry
                    </span>
                  </div>
                </>
              )}
            </div>

            <button
              className="modal-action"
              onClick={() => setSelectedOrder(null)}
            >
              Close Details
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export default Orders;
