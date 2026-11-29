import React, { useEffect, useRef, useState } from 'react';
import { Activity, ArrowUpRight, BookOpen, Check, CheckCheck, ChevronDown, ChevronRight,
  CircleHelp, ClipboardCheck, Code2, Copy, FileText, Fingerprint, KeyRound, LayoutDashboard,
  LoaderCircle, LockKeyhole, LogOut, Radio, Send, Shield, ShieldCheck, Sparkles,
  Square, Terminal, Ticket, WifiOff, X, Zap } from 'lucide-react';
import { ApiError, jsonRequest, streamRequest } from './lib/api.js';

const DEMO_TICKET = 'I reset my password, but I still can’t sign in. My shift starts in 10 minutes.';
const SAMPLES = [
  { label: 'Account lockout', text: DEMO_TICKET },
  { label: 'Software request', text: 'Please install the approved diagram application on my laptop.' },
  { label: 'General question', text: 'Where can I find printer guidance? No rush.' },
];
const pretty = value => JSON.stringify(value, null, 2);
const title = value => value ? value.replaceAll('_', ' ').replace(/^./, s => s.toUpperCase()) : '—';
const explainError = error => error.name === 'AbortError' ? 'Streaming stopped. This draft is incomplete.' :
  `${error.status && error.status !== 200 ? `HTTP ${error.status} · ` : ''}${error.message || 'Cannot reach the API. Check that FastAPI is running.'}`;

function Brand({ compact = false }) {
  return <div className={`brand ${compact ? 'compact' : ''}`}><span className="brand-symbol user-logo"><img src={`${import.meta.env.BASE_URL}logo.png`} alt="DH logo" /></span>
    <span>deskflow<span className="brand-period">.</span></span></div>;
}
function Badge({ children, variant = '', icon: Icon }) {
  return <span className={`badge ${variant}`}>{Icon && <Icon size={13} />}{children}</span>;
}
function Step({ number, label, state, description }) {
  return <div className={`pipeline-step ${state}`}><span className="step-mark">{state === 'complete' ? <Check size={15} /> : number}</span>
    <div><b>{label}</b><span>{description}</span></div></div>;
}

export default function App() {
  const [tab, setTab] = useState('workspace');
  const [health, setHealth] = useState(null);
  const [offline, setOffline] = useState(false);
  const [keyInput, setKeyInput] = useState('');
  const [activeKey, setActiveKey] = useState('');
  const [session, setSession] = useState(null);
  const [signingIn, setSigningIn] = useState(false);
  const [authError, setAuthError] = useState('');
  const [text, setText] = useState(DEMO_TICKET);
  const [triage, setTriage] = useState(null);
  const [draft, setDraft] = useState('');
  const [draftMeta, setDraftMeta] = useState(null);
  const [draftState, setDraftState] = useState('empty');
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [events, setEvents] = useState([]);
  const [eventCount, setEventCount] = useState(0);
  const [entries, setEntries] = useState([]);
  const [selected, setSelected] = useState(null);
  const [copied, setCopied] = useState(false);
  const [inspectorOpen, setInspectorOpen] = useState(true);
  const controller = useRef(null);
  const sequence = useRef(0);
  const inspectorRef = useRef(null);
  const canWork = session?.permissions?.includes('triage');
  const validText = text.trim().length > 0 && text.trim().length <= 4000;
  const selectedEntry = entries.find(entry => entry.id === selected) || entries[0];

  function beginRequest(path, method, body, key) {
    const id = ++sequence.current;
    setEntries(current => [{ id, path, method, status: 'pending', time: null,
      request: { headers: { ...(body ? { 'Content-Type': 'application/json' } : {}),
        Authorization: key ? 'Bearer [redacted]' : '(omitted)' }, ...(body ? { body } : {}) },
      response: null }, ...current].slice(0, 30));
    setSelected(id);
    return [id, performance.now()];
  }
  function finishRequest(id, start, status, response) {
    setEntries(current => current.map(entry => entry.id === id ?
      { ...entry, status, response, time: Math.round(performance.now() - start) } : entry));
  }
  async function call(path, { body, key = activeKey, signal } = {}) {
    const [id, start] = beginRequest(path, body ? 'POST' : 'GET', body, key);
    try {
      const result = await jsonRequest(path, { key, body, signal });
      finishRequest(id, start, 200, result); return result;
    } catch (e) {
      finishRequest(id, start, e.status || (e.name === 'AbortError' ? 'cancelled' : 'network'),
        { detail: e.message }); throw e;
    }
  }
  useEffect(() => {
    const abort = new AbortController();
    call('/health', { key: '', signal: abort.signal }).then(data => { setHealth(data); setOffline(false); })
      .catch(e => { if (e.name !== 'AbortError') setOffline(true); });
    return () => { abort.abort(); controller.current?.abort(); };
  }, []);

  async function connect(e) {
    e.preventDefault(); setSigningIn(true); setAuthError(''); setError('');
    try {
      const candidate = keyInput.trim();
      const result = await call('/auth/session', { key: candidate });
      if (!['agent', 'viewer'].includes(result.role) || !Array.isArray(result.permissions)) {
        throw new Error('Unexpected session response. Restart the updated FastAPI server.');
      }
      setActiveKey(candidate); setSession(result); setKeyInput(''); setNotice('Access verified by FastAPI. Your key stays in memory for this session.');
    } catch (e) { setAuthError(explainError(e)); }
    finally { setSigningIn(false); }
  }
  function disconnect() {
    controller.current?.abort(); setActiveKey(''); setSession(null); setKeyInput('');
    setTriage(null); setDraft(''); setDraftMeta(null); setDraftState('empty');
    setEvents([]); setEventCount(0); setEntries([]); setSelected(null); setError(''); setNotice('Disconnected. The key has been cleared from this session.');
  }
  function changeText(value) {
    setText(value); setTriage(null); setDraft(''); setDraftMeta(null); setDraftState('empty');
    setEvents([]); setEventCount(0); setError(''); setNotice('');
  }
  async function classify() {
    if (!canWork || !validText || busy) return;
    const abort = new AbortController(); controller.current = abort;
    setBusy('triage'); setError(''); setNotice(''); setDraft(''); setDraftMeta(null); setDraftState('empty');
    try { setTriage(await call('/tickets/triage', { body: { text }, signal: abort.signal })); }
    catch (e) { setError(explainError(e)); }
    finally { setBusy(''); controller.current = null; }
  }
  async function generate(stream = false) {
    if (!canWork || !triage || busy) return;
    const abort = new AbortController(); controller.current = abort;
    setBusy(stream ? 'stream' : 'reply'); setError(''); setNotice(''); setDraft(''); setDraftMeta(null);
    setDraftState('generating'); setEvents([]); setEventCount(0);
    const body = { text, triage };
    try {
      if (stream) {
        const [id, start] = beginRequest('/tickets/reply/stream', 'POST', body, activeKey);
        let assembled = '', count = 0;
        try {
          const metadata = await streamRequest('/tickets/reply/stream', { key: activeKey, body, signal: abort.signal,
            onEvent: (name, payload) => {
              count++; setEventCount(count);
              setEvents(current => [...current, { name, payload, index: count }].slice(-60));
              if (name === 'delta') { assembled += payload.text; setDraft(assembled); }
            } });
          setDraftMeta(metadata); setDraftState('complete');
          finishRequest(id, start, 200, { ...metadata, draft: assembled, sse_events: count });
        } catch (e) {
          finishRequest(id, start, e.status || (e.name === 'AbortError' ? 'cancelled' : 'network'),
            { detail: e.message, complete: false, sse_events: count }); throw e;
        }
      } else {
        const result = await call('/tickets/reply', { body, signal: abort.signal });
        setDraft(result.draft); setDraftMeta(result); setDraftState('complete');
      }
    } catch (e) { setDraftState('incomplete'); setError(explainError(e)); }
    finally { setBusy(''); controller.current = null; }
  }
  async function demonstrate(kind) {
    setError(''); setNotice(''); setInspectorOpen(true);
    try {
      if (kind === '401') await call('/auth/session', { key: '' });
      else await call('/tickets/triage', { body: { text: kind === '422' ? '   ' : text } });
    } catch (e) {
      const expected = Number(kind);
      if (e.status === expected) setNotice(`Expected HTTP ${kind} observed. ${kind === '401' ? 'No key was sent.' : kind === '403' ? 'The viewer key is valid, but its role has no ticket permission.' : 'The server rejected a blank ticket before calling AI.'}`);
      else setError(explainError(e));
    }
    inspectorRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
  async function copyDraft() {
    try { await navigator.clipboard.writeText(draft); setCopied(true); setTimeout(() => setCopied(false), 1800); }
    catch { setNotice('Select and copy the draft text manually; clipboard access is unavailable.'); }
  }
  function showInspector() { setTab('workspace'); setInspectorOpen(true);
    setTimeout(() => inspectorRef.current?.scrollIntoView({ behavior: 'smooth' }), 40); }

  return <div className="app-shell">
    <aside className="sidebar">
      <Brand />
      <div className="workspace-switch"><span className="workspace-icon">W3</span><div><b>Classroom workspace</b><span>IT support · teaching lab</span></div><ChevronDown size={15} /></div>
      <div className="nav-label">WORKSPACE</div>
      <nav aria-label="Main navigation">
        <button className={tab === 'workspace' ? 'nav-item active' : 'nav-item'} onClick={() => setTab('workspace')}><LayoutDashboard size={18} />Ticket studio<span className="nav-shortcut">01</span></button>
        <button className="nav-item" onClick={showInspector}><Code2 size={18} />API activity<span className="nav-count">{entries.length}</span></button>
        <button className={tab === 'learn' ? 'nav-item active' : 'nav-item'} onClick={() => setTab('learn')}><BookOpen size={18} />How it works</button>
      </nav>
      <div className="sidebar-session">
        <div className="session-heading"><Fingerprint size={19} /><b>{session ? 'Access verified' : 'Connect to your API'}</b></div>
        {session ? <><div className="session-role"><Badge variant="green" icon={ShieldCheck}>{title(session.role)} access</Badge></div>
          <p>{session.role === 'agent' ? 'Triage tickets and create reply drafts.' : 'Explore the interface. Ticket actions require agent permission.'}</p>
          <button className="sidebar-button" onClick={disconnect}><LogOut size={15} />Disconnect</button></> :
          <form onSubmit={connect}><p>Use the classroom key from <code>GATEWAY_API_KEY</code> in your .env file.</p>
            <label htmlFor="gateway-key">Classroom access key</label>
            <div className="key-input"><KeyRound size={15} /><input id="gateway-key" name="gateway-key" type="password" value={keyInput} onChange={e => setKeyInput(e.target.value)} placeholder="Enter your gateway key" autoComplete="off" spellCheck="false" required /></div>
            {authError && <p className="auth-error" role="alert">{authError}</p>}
            <button className="connect-button" type="submit" disabled={signingIn || !keyInput.trim()}>{signingIn ? <LoaderCircle className="spin" size={16} /> : <LockKeyhole size={15} />}{signingIn ? 'Verifying…' : 'Connect securely'}</button>
            <span className="session-footnote">Session memory only. Never saved.</span>
          </form>}
      </div>
      <div className="sidebar-bottom"><span className="lab-symbol"><Sparkles size={16} /></span><div><b>Built for learning</b><span>Week 3 · FastAPI + React</span></div></div>
    </aside>

    <div className="main-shell">
      <header className="topbar"><div className="breadcrumb">Workspace <ChevronRight size={13} /><b>{tab === 'learn' ? 'How it works' : 'Ticket studio'}</b></div>
        <div className="topbar-actions"><span className={`connection ${offline ? 'offline' : ''}`}><span />{offline ? 'API offline' : health ? 'FastAPI connected' : 'Connecting…'}</span>
          <span className="topbar-divider" /><a href="/docs" target="_blank" rel="noreferrer">API docs <ArrowUpRight size={14} /></a><span className="avatar">W3</span></div></header>
      <main>
        <div className="page-heading"><div><div className="eyebrow"><span />THE SUPPORT WORKSPACE</div><h1>{tab === 'learn' ? 'See what happens behind the screen.' : 'A little clarity. A better reply.'}</h1>
          <p>{tab === 'learn' ? 'One interface. Real API calls. Every boundary made visible.' : 'Understand the ticket, choose the right policy, and draft a thoughtful response.'}</p></div>
          <div className="mode-label"><span className={health?.mode === 'live' ? 'mode-dot live' : 'mode-dot'} />{health ? `${title(health.mode)} mode` : 'Checking API'}<span className="local-pill">LOCAL</span></div></div>

        {offline && <div className="alert error" role="alert"><WifiOff size={18} /><div><b>FastAPI is not reachable.</b><span>Start Uvicorn on port 8000, then refresh this page.</span></div></div>}
        {error && <div className="alert error" role="alert"><CircleHelp size={18} /><div><b>Something needs attention</b><span>{error}</span></div><button aria-label="Dismiss error" onClick={() => setError('')}><X size={17} /></button></div>}
        {notice && <div className="alert notice" role="status"><CheckCheck size={18} /><span>{notice}</span><button aria-label="Dismiss notification" onClick={() => setNotice('')}><X size={17} /></button></div>}

        {tab === 'learn' ? <section className="learn-content">
          <div className="learn-banner"><div className="learn-banner-icon"><Code2 size={38} /></div><div><div className="eyebrow">FOLLOW THE REQUEST</div><h2>From a click to a complete draft.</h2><p>The React UI calls FastAPI. FastAPI checks access, applies rules, and talks to AI. The browser never receives an OpenRouter key.</p></div></div>
          <div className="learning-grid">{[
            [KeyRound, 'Authentication', 'Who is making the request?', 'The classroom key is sent in an Authorization: Bearer header. GET /auth/session verifies it without calling AI. Missing or invalid keys return 401.'],
            [ShieldCheck, 'Authorization', 'What is this key allowed to do?', 'FastAPI resolves the role from the key. Agents can triage and draft. Viewers can connect but receive 403 for ticket actions—even with a valid key.'],
            [Send, 'Typed POST calls', 'What does the browser send?', 'fetch sends JSON to /tickets/triage. Its typed response becomes the triage field in the next POST to /tickets/reply. Pydantic validates both requests.'],
            [Radio, 'SSE streaming', 'How does text arrive live?', 'A streaming POST reads delta events with a ReadableStream. Text builds incrementally. Only done marks success; error or an early close leaves an incomplete draft.'],
          ].map(([Icon, heading, question, detail]) => <article className="learning-card" key={heading}><Icon size={23} /><h3>{heading}</h3><b>{question}</b><p>{detail}</p></article>)}</div>
          <div className="boundary-map"><span><LayoutDashboard size={20} /><b>React browser</b><small>Gateway key in memory</small></span><ChevronRight /><span><Shield size={20} /><b>FastAPI</b><small>Auth, permissions, policy</small></span><ChevronRight /><span><Sparkles size={20} /><b>OpenRouter</b><small>Jev + reply model</small></span></div>
          <div className="learn-note"><LockKeyhole size={19} /><p>This classroom lab uses shared API keys with agent/viewer roles. It has no user accounts, passwords, JWTs, or OAuth. Browser refresh clears the key. The built UI uses the same origin as FastAPI; Vite development uses a proxy, so no wildcard CORS rule is needed.</p></div>
          <button className="button primary" onClick={() => setTab('workspace')}>Open ticket studio</button>
        </section> : <>
          <section className="pipeline" aria-label="Ticket workflow">
            <Step number="1" label="Write a ticket" description="Start with the customer's words" state={triage ? 'complete' : 'current'} />
            <div className="pipeline-line" /><Step number="2" label="Triage with Jev" description="Category, priority & review" state={triage ? 'complete' : busy === 'triage' ? 'current' : ''} />
            <div className="pipeline-line" /><Step number="3" label="Create a reply" description="Grounded in approved policy" state={draftState === 'complete' ? 'complete' : busy === 'reply' || busy === 'stream' ? 'current' : ''} />
            <Badge variant="subtle" icon={ShieldCheck}>Always a draft</Badge>
          </section>

          {!session && <div className="access-note"><LockKeyhole size={15} /><span>Connect your classroom key in the sidebar to start. Public health checks are already available.</span></div>}
          {session?.role === 'viewer' && <div className="viewer-note"><Shield size={19} /><div><b>You're connected as a viewer.</b><span>Authentication passed. Your role cannot create triage results or drafts.</span></div><button onClick={() => demonstrate('403')}>Test restricted POST</button></div>}

          <div className="studio-grid">
            <section className="panel ticket-panel"><div className="panel-header"><div className="section-title"><span className="icon-box"><Ticket size={19} /></span><h2>Incoming ticket</h2></div><span className="tiny-tag">SYNTHETIC EXAMPLE</span></div>
              <div className="ticket-content"><label className="field-label" htmlFor="ticket-text">What does the customer need help with?</label><textarea id="ticket-text" value={text} onChange={e => changeText(e.target.value)} disabled={Boolean(busy)} maxLength={4500} spellCheck="false" />
                <div className="ticket-caption"><span><LockKeyhole size={12} />Use synthetic tickets only</span><span className={text.trim().length > 4000 ? 'text-danger' : ''}>{text.trim().length.toLocaleString()} / 4,000</span></div>
                <div className="sample-row"><span>Try a sample</span><div>{SAMPLES.map(sample => <button key={sample.label} className={text === sample.text ? 'sample active' : 'sample'} onClick={() => changeText(sample.text)} disabled={Boolean(busy)}>{sample.label}</button>)}</div></div>
                <button className="button primary triage-button" onClick={classify} disabled={!canWork || !validText || Boolean(busy)}>{busy === 'triage' ? <LoaderCircle className="spin" size={17} /> : <Sparkles size={17} />}{busy === 'triage' ? 'Understanding the ticket…' : 'Triage ticket'}<span className="button-keycap">JEV</span></button>
                <div className={`triage-result ${triage ? 'ready' : ''}`}><div className="result-heading"><span><Activity size={16} />Triage result</span>{triage ? <Badge variant="green">Complete</Badge> : <span className="muted">Awaiting triage</span>}</div>
                  <div className="triage-values"><div><span>Category</span><b>{triage ? title(triage.category) : '—'}</b></div><div><span>Priority</span><b className={triage?.priority === 'high' ? 'priority-high' : ''}>{triage ? title(triage.priority) : '—'}{triage?.priority === 'high' && <span className="priority-dot" />}</b></div><div><span>Review</span><b>{triage ? triage.review_required ? 'Required' : 'Standard' : '—'}</b></div></div>
                  {triage?.review_required && <div className="review-note"><Shield size={14} />High priority. A human must review the reply.</div>}
                </div>
              </div>
            </section>

            <section className="panel draft-panel"><div className="panel-header"><div className="section-title"><span className="icon-box mint"><FileText size={19} /></span><h2>Reply studio</h2></div><Badge variant="subtle" icon={ShieldCheck}>Draft only</Badge></div>
              <div className="draft-body"><div className="draft-toolbar"><span><span className={`draft-status ${draftState}`} />{draftState === 'generating' ? busy === 'stream' ? 'Streaming response' : 'Writing your draft' : draftState === 'complete' ? 'Ready for your review' : draftState === 'incomplete' ? 'Incomplete · retry before use' : 'Your next reply starts here'}</span>{draftState === 'complete' && <button className="icon-button" onClick={copyDraft} title="Copy draft" aria-label="Copy draft">{copied ? <Check size={16} /> : <Copy size={16} />}</button>}</div>
                {draft || draftState === 'generating' ? <div className={`draft-text ${draftState === 'incomplete' ? 'incomplete' : ''}`} aria-live="polite" aria-atomic="false">{draft || <span className="writing-placeholder">Finding the right words…</span>}{draftState === 'generating' && <span className="typing-caret" />}</div> : <div className="draft-empty"><div className="empty-illustration"><div className="paper"><span /><span /><span /><i /><span /><span /></div><span className="sparkle-orbit"><Sparkles size={21} /></span></div><h3>A helpful reply, a thoughtful start.</h3><p>Triage the ticket first. Then create a reply<br />using your approved support policy.</p></div>}
                <div className="draft-metadata"><span><ClipboardCheck size={14} />{draftMeta ? `Policy ${draftMeta.policy_id}` : 'Approved policy selected by FastAPI'}</span>{eventCount > 0 && <span><Radio size={13} />{eventCount} SSE events</span>}</div>
              </div>
              <div className="draft-actions"><button className="button secondary" onClick={() => generate(false)} disabled={!canWork || !triage || Boolean(busy)}>{busy === 'reply' ? <LoaderCircle className="spin" size={16} /> : <FileText size={16} />}Generate draft</button>
                {busy === 'stream' ? <button className="button stream stop" onClick={() => controller.current?.abort()}><Square size={14} />Stop streaming</button> : <button className="button stream" onClick={() => generate(true)} disabled={!canWork || !triage || Boolean(busy)}><Radio size={16} />Stream reply</button>}</div>
            </section>
          </div>

          <section className="panel inspector" ref={inspectorRef}><div className="inspector-header"><button className="inspector-toggle" onClick={() => setInspectorOpen(!inspectorOpen)} aria-expanded={inspectorOpen}><Terminal size={18} /><h2>Under the hood</h2><span>Actual requests. Real responses.</span><ChevronDown size={16} className={inspectorOpen ? '' : 'collapsed'} /></button><span className="inspector-live"><span />API ACTIVITY</span></div>
            {inspectorOpen && <><div className="demo-controls"><span>Explore the API boundaries</span><button onClick={() => demonstrate('401')} disabled={Boolean(busy)}>Test 401 · no key</button><button onClick={() => demonstrate('422')} disabled={!canWork || Boolean(busy)}>Test 422 · invalid input</button>{session?.role === 'viewer' && <button onClick={() => demonstrate('403')}>Test 403 · viewer</button>}<span className="masked-label"><ShieldCheck size={12} />Keys are redacted</span></div>
              <div className="inspector-grid"><div className="request-list" aria-label="Request history">{entries.map(entry => <button key={entry.id} className={selectedEntry?.id === entry.id ? 'request-row selected' : 'request-row'} onClick={() => setSelected(entry.id)}><span className={`method ${entry.method.toLowerCase()}`}>{entry.method}</span><span className="request-path">{entry.path}</span><span className={`http-status ${typeof entry.status === 'number' && entry.status >= 400 ? 'failed' : ''}`}>{entry.status === 'pending' ? <LoaderCircle className="spin" size={12} /> : entry.status}</span></button>)}</div>
                <div className="request-detail">{selectedEntry && <><div className="request-detail-heading"><b>{selectedEntry.method} {selectedEntry.path}</b><span>{selectedEntry.time !== null ? `${selectedEntry.time} ms` : 'Waiting…'}</span></div><div className="payload-columns"><div><span className="code-label">REQUEST</span><pre>{pretty(selectedEntry.request)}</pre></div><div><span className="code-label">RESPONSE</span><pre>{selectedEntry.response ? pretty(selectedEntry.response) : 'Waiting for the API…'}</pre></div></div></>}</div></div>
              {events.length > 0 && <div className="stream-timeline"><div className="event-heading"><Radio size={14} /><b>SSE event stream</b><span>{eventCount} events · only done confirms completion</span></div><div className="event-scroll">{events.map(event => <div className="event-row" key={event.index}><span className="event-index">{String(event.index).padStart(2, '0')}</span><span className={`event-name ${event.name}`}>{event.name}</span><code>{pretty(event.payload)}</code></div>)}</div></div>}
            </>}
          </section>
          <footer className="page-footer"><span><ShieldCheck size={14} />AI drafts. People decide.</span><span>React + FastAPI <span className="footer-dot">·</span> Week 3 teaching lab</span></footer>
        </>}
      </main>
    </div>
  </div>;
}
