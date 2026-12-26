import { useEffect, useState } from "react";

const API = "/api";

function JsonBlock({ value }) {
  if (value === null || value === undefined) return <pre>null</pre>;
  return <pre>{JSON.stringify(value, null, 2)}</pre>;
}

export default function App() {
  const [threadId, setThreadId] = useState("refund-101");
  const [orderId, setOrderId] = useState("ORD-101");
  const [status, setStatus] = useState(null);
  const [approvals, setApprovals] = useState([]);
  const [history, setHistory] = useState(null);
  const [message, setMessage] = useState("");

  async function loadApprovals() {
    const res = await fetch(`${API}/approvals`);
    if (res.ok) setApprovals(await res.json());
  }

  async function loadStatus(id = threadId) {
    const res = await fetch(`${API}/refund/${id}`);
    if (res.ok) setStatus(await res.json());
    else setStatus(null);
  }

  async function loadHistory(id = threadId) {
    const res = await fetch(`${API}/refund/${id}/history`);
    if (res.ok) setHistory(await res.json());
    else setHistory(null);
  }

  useEffect(() => {
    loadApprovals();
    loadStatus();
  }, []);

  async function startWorkflow() {
    setMessage("");
    const res = await fetch(`${API}/refund/${threadId}?order_id=${orderId}`, {
      method: "POST",
    });
    const data = await res.json();
    if (!res.ok) {
      setMessage(`Error: ${data.detail}`);
      return;
    }
    setStatus(data.status);
    loadApprovals();
  }

  async function resetDemo() {
    if (!window.confirm("Wipe business.db and checkpoints.db and start over?")) return;
    setMessage("");
    setStatus(null);
    setHistory(null);
    const res = await fetch(`${API}/reset`, { method: "POST" });
    if (!res.ok) {
      setMessage("Reset failed");
      return;
    }
    loadApprovals();
  }

  async function decide(thread, approved) {
    setMessage("");
    const action = approved ? "approve" : "reject";
    const res = await fetch(`${API}/refund/${thread}/${action}`, { method: "POST" });
    const data = await res.json();
    if (!res.ok) {
      setMessage(`Error: ${data.detail}`);
      return;
    }
    setStatus(data.status);
    loadApprovals();
  }

  async function resume(thread) {
    setMessage("");
    const res = await fetch(`${API}/refund/${thread}/resume`, { method: "POST" });
    const data = await res.json();
    if (!res.ok) {
      setMessage(`Error: ${data.detail}`);
      return;
    }
    setStatus(data.status);
    loadApprovals();
  }

  return (
    <div className="container">
      <h1>Stage 8 — LangGraph HITL + Failure Recovery</h1>

      <section className="card">
        <h2>Start a refund workflow</h2>
        <div className="row">
          <label>
            Thread ID
            <input value={threadId} onChange={(e) => setThreadId(e.target.value)} />
          </label>
          <label>
            Order ID
            <input value={orderId} onChange={(e) => setOrderId(e.target.value)} />
          </label>
          <button onClick={startWorkflow}>Start</button>
          <button onClick={() => loadStatus()}>Refresh status</button>
          <button onClick={() => loadHistory()}>Load history</button>
          <button className="danger" onClick={resetDemo}>Reset demo</button>
        </div>
        {message && <p className="error">{message}</p>}
      </section>

      <section className="card">
        <h2>Pending approvals</h2>
        {approvals.length === 0 ? (
          <p>No pending approvals.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Approval ID</th>
                <th>Order ID</th>
                <th>Return ID</th>
                <th>Amount</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {approvals.map((a) => (
                <tr key={a.approval_id}>
                  <td>{a.approval_id}</td>
                  <td>{a.order_id}</td>
                  <td>{a.return_id}</td>
                  <td>₹{a.amount.toLocaleString()}</td>
                  <td>🟡 {a.status}</td>
                  <td>
                    <button onClick={() => decide(threadId, true)}>Approve</button>
                    <button onClick={() => decide(threadId, false)}>Reject</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section className="card">
        <h2>Workflow status</h2>
        {!status ? (
          <p>No workflow loaded.</p>
        ) : (
          <>
            <p>
              <strong>Status:</strong> {status.status} &nbsp;|&nbsp;
              <strong>Next:</strong> {status.next.join(", ") || "?"}
            </p>
            {status.interrupts.length > 0 && (
              <div className="interrupt">
                <strong>Waiting for approval:</strong>{" "}
                {JSON.stringify(status.interrupts[0].value)}
                <div className="row">
                  <button onClick={() => decide(status.thread_id, true)}>Approve</button>
                  <button onClick={() => decide(status.thread_id, false)}>Reject</button>
                </div>
              </div>
            )}
            {status.status === "RUNNING" && (
              <button onClick={() => resume(status.thread_id)}>Resume failed step</button>
            )}
            <JsonBlock value={status.values} />
          </>
        )}
      </section>

      <section className="card">
        <h2>Checkpoint history</h2>
        {!history ? (
          <p>No history loaded.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Step</th>
                <th>Completed node</th>
                <th>Next node</th>
                <th>Refund status</th>
              </tr>
            </thead>
            <tbody>
              {history.checkpoints.map((c, i) => {
                const next = c.next.length ? c.next.join(", ") : "—";
                const prev = history.checkpoints[i + 1];
                const completed = prev && prev.next.length ? prev.next.join(", ") : "—";
                return (
                  <tr key={i}>
                    <td>{c.step}</td>
                    <td>{completed}</td>
                    <td>{next}</td>
                    <td>{c.values.refund_status || "—"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </section>
    </div>
  );
}
