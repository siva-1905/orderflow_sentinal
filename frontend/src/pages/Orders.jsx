
import { useState } from "react";
import { Search, Eye, X, ShoppingBag, CheckCircle, Clock, AlertCircle } from "lucide-react";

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
    `${order.id} ${order.customer} ${order.product} ${order.status}`
      .toLowerCase()
      .includes(search.toLowerCase())
  );

  const summary = [
    { title: "Total Orders", value: "1,284", icon: ShoppingBag, type: "total" },
    { title: "Successful", value: "1,245", icon: CheckCircle, type: "success" },
    { title: "Processing", value: "27", icon: Clock, type: "processing" },
    { title: "Failed", value: "12", icon: AlertCircle, type: "failed" },
  ];

  return (
    <div className="orders-page">
      <div className="orders-heading">
        <div>
          <span className="orders-eyebrow">ORDER OPERATIONS</span>
          <h1>Orders Management</h1>
          <p>Monitor and track customer order processing.</p>
        </div>
        <span className="orders-demo-tag">SAMPLE DATA</span>
      </div>

      <div className="orders-summary">
        {summary.map((item) => {
          const Icon = item.icon;
          return (
            <div className={`order-summary-card ${item.type}`} key={item.title}>
              <div className="summary-top">
                <span>{item.title}</span>
                <Icon size={19} />
              </div>
              <h2>{item.value}</h2>
            </div>
          );
        })}
      </div>

      <div className="orders-table-card">
        <div className="table-header">
          <div>
            <h2>Recent Orders</h2>
            <p>Track order processing status</p>
          </div>

          <div className="orders-search">
            <Search size={17} />
           <input
  id="order-search"
  name="orderSearch"
  type="text"
  aria-label="Search orders"
  placeholder="Search orders..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            {search && (
              <button
                className="clear-search"
                onClick={() => setSearch("")}
                aria-label="Clear search"
              >
                <X size={15} />
              </button>
            )}
          </div>
        </div>

        <div className="orders-table-scroll">
          <table className="orders-table">
            <thead>
              <tr>
                <th>ORDER ID</th>
                <th>CUSTOMER</th>
                <th>PRODUCT</th>
                <th>CURRENT STAGE</th>
                <th>STATUS</th>
                <th>LAST UPDATED</th>
                <th>ACTION</th>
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
                      <span className="status-dot" />
                      {order.status}
                    </span>
                  </td>
                  <td>{order.time}</td>
                  <td>
                    <button
                      className="view-button"
                      onClick={() => setSelectedOrder(order)}
                    >
                      <Eye size={15} />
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

        <div className="orders-table-footer">
          Showing {filteredOrders.length} of {ordersData.length} sample orders
        </div>
      </div>

      {selectedOrder && (
        <div
          className="order-modal-overlay"
          onClick={() => setSelectedOrder(null)}
        >
          <div
            className="order-modal"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="order-modal-header">
              <div>
                <span className="orders-eyebrow">ORDER INFORMATION</span>
                <h2>Order Details</h2>
                <p>{selectedOrder.id}</p>
              </div>

              <button
                className="modal-close"
                onClick={() => setSelectedOrder(null)}
                aria-label="Close details"
              >
                <X size={19} />
              </button>
            </div>

            <div className="modal-details">
              <Detail label="Customer" value={selectedOrder.customer} />
              <Detail label="Product" value={selectedOrder.product} />
              <Detail label="Current Stage" value={selectedOrder.stage} />
              <div className="detail-row">
                <span>Status</span>
                <span className={`order-status ${selectedOrder.status.toLowerCase()}`}>
                  <span className="status-dot" />
                  {selectedOrder.status}
                </span>
              </div>
              <Detail label="Last Updated" value={selectedOrder.time} />

              {selectedOrder.id === "ORD-1025" && (
                <>
                  <div className="failure-details">
                    <h3><AlertCircle size={17} /> API Failure Detected</h3>
                    <Detail label="Service" value="Provisioning API" />
                    <Detail label="Error" value="HTTP 504 Gateway Timeout" />
                    <Detail label="Impact" value="Order provisioning delayed" />
                  </div>

                  <div className="ai-diagnosis-card">
                    <div className="ai-title">
                      <span>AI Diagnosis</span>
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
                    <p className="demo-disclaimer">
                      Illustrative recommendation only. Not a verified recovery action.
                    </p>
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

function Detail({ label, value }) {
  return (
    <div className="detail-row">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

export default Orders;
