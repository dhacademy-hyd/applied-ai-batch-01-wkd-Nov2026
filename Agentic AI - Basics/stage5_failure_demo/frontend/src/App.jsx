import { useEffect, useState } from "react";

const API = "/api";

function JsonBlock({ value }) {
  if (value === null || value === undefined) return <pre>null</pre>;
  return <pre>{JSON.stringify(value, null, 2)}</pre>;
}

function tryParseJson(value) {
  if (typeof value !== "string") return value;
  try {
    return JSON.parse(value);
  } catch {
    return value;
  }
}

function CheckpointState({ value }) {
  if (!value) return <pre>null</pre>;

  const sessions = (value.sessions || []).map((s) => ({
    ...s,
    messages: tryParseJson(s.messages),
  }));

  return (
    <>
      <h4>sessions</h4>
      {sessions.length === 0 ? (
        <p>No sessions.</p>
      ) : (
        sessions.map((s) => (
          <div key={s.session_id} className="session-row">
            <p>
              <strong>{s.session_id}</strong> — {s.status} — {s.updated_at}
            </p>
            <SessionMessages raw={s.messages} />
          </div>
        ))
      )}
      <h4>counters</h4>
      <JsonBlock value={value.counters} />
    </>
  );
}

function SessionMessages({ raw }) {
  let parsed = raw;
  if (typeof raw === "string") {
    try {
      parsed = JSON.parse(raw);
    } catch {
      return <pre>{raw}</pre>;
    }
  }

  if (!Array.isArray(parsed)) return <JsonBlock value={parsed} />;

  return (
    <div className="messages">
      {parsed.map((msg, i) => {
        const type = msg.type || "unknown";
        const content = msg.data?.content ?? msg.content ?? "";
        const text =
          typeof content === "string" ? content : JSON.stringify(content, null, 2);
        const toolCalls = msg.data?.tool_calls || [];
        return (
          <div key={i} className={`message message-${type}`}>
            <div className="message-head">
              <span className="badge">{type}</span>
              <span className="message-index">#{i + 1}</span>
            </div>
            {text && <pre>{text}</pre>}
            {toolCalls.length > 0 && (
              <div className="tool-calls">
                <strong>tool_calls</strong>
                <pre>{JSON.stringify(toolCalls, null, 2)}</pre>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

function StateSummary({ state }) {
  if (!state) return null;
  const business = state.business || {};
  const checkpoints = state.checkpoints || {};
  const rows = [
    ...Object.entries(business).map(([k, v]) => [`business.${k}`, v.length]),
    ...Object.entries(checkpoints).map(([k, v]) => [`checkpoints.${k}`, v.length]),
  ];
  return (
    <table className="summary">
      <thead>
        <tr>
          <th>Table</th>
          <th>Rows</th>
        </tr>
      </thead>
      <tbody>
        {rows.map(([name, count]) => (
          <tr key={name}>
            <td>{name}</td>
            <td>{count}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default function App() {
  const [sessionId, setSessionId] = useState("s1");
  const [message, setMessage] = useState(
    "My laptop ORD-101 is damaged. Please return it and process my refund."
  );
  const [reply, setReply] = useState(null);
  const [error, setError] = useState("");
  const [approvals, setApprovals] = useState([]);
  const [state, setState] = useState(null);
  const [session, setSession] = useState(null);
  const [loading, setLoading] = useState(false);
  const [lastRefreshed, setLastRefreshed] = useState(null);

  async function loadApprovals() {
    const res = await fetch(`${API}/approvals?include_all=true`);
    if (res.ok) setApprovals(await res.json());
  }

  async function loadState() {
    setLoading(true);
    try {
      const res = await fetch(`${API}/state`);
      if (res.ok) {
        setState(await res.json());
        setLastRefreshed(new Date().toLocaleTimeString());
      }
    } finally {
      setLoading(false);
    }
  }

  async function loadSession(id = sessionId) {
    const res = await fetch(`${API}/sessions/${id}`);
    if (res.ok) setSession(await res.json());
    else setSession(null);
  }

  useEffect(() => {
    loadApprovals();
    loadState();
  }, []);

  async function sendMessage() {
    setError("");
    setReply(null);
    const res = await fetch(`${API}/chat/${sessionId}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
    });
    const data = await res.json();
    if (!res.ok) {
      setError(data.detail || "Request failed");
      loadState();
      loadSession();
      return;
    }
    setReply(data);
    loadApprovals();
    loadState();
    loadSession();
  }

  async function resetDemo() {
    if (!window.confirm("Wipe business.db and checkpoints.db and start over?")) return;
    setError("");
    setReply(null);
    setSession(null);
    const res = await fetch(`${API}/reset`, { method: "POST" });
    if (!res.ok) {
      setError("Reset failed");
      return;
    }
    loadApprovals();
    loadState();
  }

  async function decide(approvalId, action) {
    setError("");
    const res = await fetch(`${API}/approvals/${approvalId}/${action}`, {
      method: "POST",
    });
    const data = await res.json();
    if (!res.ok) {
      setError(data.detail || "Request failed");
      return;
    }
    loadApprovals();
    loadState();
  }

  return (
    <div className="container">
      <h1>Stage 5 — Agent Failure Demo</h1>

      <section className="card">
        <h2>Send a customer message</h2>
        <div className="row">
          <label>
            Session ID
            <input value={sessionId} onChange={(e) => setSessionId(e.target.value)} />
          </label>
        </div>
        <label className="full">
          Message
          <textarea
            rows={3}
            value={message}
            onChange={(e) => setMessage(e.target.value)}
          />
        </label>
        <div className="row">
          <button onClick={sendMessage}>Send</button>
          <button onClick={() => loadSession()}>Load session</button>
          <button
            onClick={() => { loadState(); loadApprovals(); }}
            disabled={loading}
          >
            {loading ? "Refreshing..." : "Refresh state"}
          </button>
          <button className="danger" onClick={resetDemo}>
            Reset demo
          </button>
          {lastRefreshed && (
            <span className="refreshed">Last refreshed: {lastRefreshed}</span>
          )}
        </div>
        {error && <p className="error">Error: {error}</p>}
        {reply && (
          <div className="reply">
            <strong>Status:</strong> {reply.status}
            <pre>{reply.reply}</pre>
          </div>
        )}
      </section>

      <section className="card">
        <h2>Manager approvals</h2>
        {approvals.length === 0 ? (
          <p>No approvals yet.</p>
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
                  <td>
                    <span className={`status status-${a.status.toLowerCase()}`}>
                      {a.status === "PENDING" ? "🟡" : a.status === "APPROVED" ? "✅" : "❌"}{" "}
                      {a.status}
                    </span>
                  </td>
                  <td>
                    <button
                      onClick={() => decide(a.approval_id, "approve")}
                      disabled={a.status !== "PENDING"}
                    >
                      Approve
                    </button>
                    <button
                      onClick={() => decide(a.approval_id, "reject")}
                      disabled={a.status !== "PENDING"}
                    >
                      Reject
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section className="card">
        <h2>Session</h2>
        {!session ? (
          <p>No session loaded.</p>
        ) : (
          <>
            <p>
              <strong>Status:</strong> {session.status} &nbsp;|&nbsp;
              <strong>Updated:</strong> {session.updated_at}
            </p>
            <SessionMessages raw={session.messages} />
          </>
        )}
      </section>

      <section className="card">
        <h2>Persisted state</h2>
        {!state ? (
          <p>No state loaded.</p>
        ) : (
          <>
            <StateSummary state={state} />
            <h3>business.db</h3>
            <JsonBlock value={state.business} />
            <h3>checkpoints.db</h3>
            <CheckpointState value={state.checkpoints} />
          </>
        )}
      </section>
    </div>
  );
}
