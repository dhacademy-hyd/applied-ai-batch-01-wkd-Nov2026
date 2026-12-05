import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { ARTICLE_IDS, DEMO_URLS, streamMock } from './mock.js';
import { streamApi } from './stream.js';
import './styles.css';

const DEFAULT_MODE = import.meta.env.VITE_MODE === 'live' ? 'live' : 'mock';
const STAGE_NAMES = { ui: 'UI', api: 'API', fetch: 'Fetch', summary: 'Summary', writer: 'Writer', evaluator: 'Evaluator' };
const elapsed = (ms) => `${(ms / 1000).toFixed(2)}s`;

function clientEvent(id, timestamp, elapsedMs, status, message) {
  return { request_id: id, timestamp, elapsed_ms: elapsedMs, stage: 'ui', status, message };
}

function safeUrl(value) {
  try {
    const url = new URL(value);
    return ['http:', 'https:'].includes(url.protocol) ? url.href : null;
  } catch {
    return null;
  }
}

function checkApproval(event, lastReview) {
  const newsletter = event.newsletter;
  const text = (value) => typeof value === 'string' && Boolean(value.trim());
  if (lastReview?.verdict !== 'pass' || event.attempt !== lastReview.attempt || !newsletter ||
      !text(newsletter.headline) || !text(newsletter.introduction) ||
      !Array.isArray(newsletter.sections) || !newsletter.sections.length ||
      !newsletter.sections.every((section) => section && text(section.heading) && text(section.body) &&
        Array.isArray(section.source_ids) && section.source_ids.length && section.source_ids.every((id) => ARTICLE_IDS.includes(id))) ||
      !Array.isArray(newsletter.sources) || newsletter.sources.length !== ARTICLE_IDS.length ||
      !newsletter.sources.every((source, index) => source && source.id === ARTICLE_IDS[index] && text(source.title) && safeUrl(source.url))) {
    throw new Error('The API sent an incomplete result or the matching evaluator approval was missing. Check the request trace and retry.');
  }
  return newsletter;
}

function Status({ event }) {
  const status = event?.verdict || event?.status || 'waiting';
  const label = { waiting: 'Waiting', started: 'Running', retrying: 'Retrying', finished: 'Complete', pass: 'Passed', revise: 'Revise', failed: 'Failed' }[status];
  return <span className={`status status-${status}`}><span aria-hidden="true" />{label || status}</span>;
}

function Activity({ events, requestId, elapsedMs, running, runMode, error }) {
  const timeline = useRef(null);
  const latest = (stage, id) => events.findLast((event) => event.stage === stage && event.article_id === id);
  const completed = events.some((event) => event.stage === 'ui' && event.status === 'rendered');
  const waiting = running && !events.length;
  const models = ['summary', 'writer', 'evaluator'].flatMap((stage) => {
    const model = events.findLast((event) => event.stage === stage && event.model)?.model;
    return model ? [{ stage, model }] : [];
  });

  useEffect(() => {
    if (timeline.current) timeline.current.scrollTop = timeline.current.scrollHeight;
  }, [events]);

  return (
    <section className="panel activity" aria-labelledby="activity-title">
      <div className="panel-heading">
        <div><h2 id="activity-title">Live activity</h2><p>Follow the request from submission to review.</p></div>
        <span className={`run-pill${running ? ' is-running' : ''}`}><span aria-hidden="true" />
          {running ? 'Running' : error ? 'Failed' : completed ? 'Complete' : 'Idle'}
        </span>
      </div>
      <div className="activity-meta">
        <div><span>Request ID</span><strong className="request-id" data-testid="request-id">{requestId || (waiting ? 'Awaiting API' : '—')}</strong></div>
        <div><span>Elapsed</span><strong className="elapsed">{elapsed(elapsedMs)}</strong></div>
      </div>
      {runMode && <p className="active-mode">{({ mock: 'Mock replay', demo: 'FastAPI demo · local fixtures', openrouter: 'FastAPI · OpenRouter' })[runMode] || runMode}</p>}
      {models.length > 0 && <dl className="stage-models" aria-label="Models used by stage">
        {models.map(({ stage, model }) => <div key={stage}><dt>{STAGE_NAMES[stage]}</dt><dd><code>{model}</code></dd></div>)}
      </dl>}
      <table className="article-status">
        <thead><tr><th scope="col">Article</th><th scope="col">Fetch</th><th scope="col">Summary</th></tr></thead>
        <tbody>{ARTICLE_IDS.map((id) => (
          <tr key={id}><th scope="row">{id}</th><td><Status event={latest('fetch', id)} /></td><td><Status event={latest('summary', id)} /></td></tr>
        ))}</tbody>
      </table>
      <div className="stage-status">
        <div>Writer <Status event={latest('writer')} /></div>
        <div>Evaluator <Status event={latest('evaluator')} /></div>
      </div>
      <div className="trace-heading"><h3>Event log</h3><span>{events.length} {events.length === 1 ? 'event' : 'events'}</span></div>
      <div className="timeline" ref={timeline} role="log" aria-label="Workflow event log" tabIndex="0">
        {events.length ? <ol>{events.map((event, index) => (
          <li key={`${event.request_id}-${index}`} data-stage={event.stage} data-status={event.status}
              data-article={event.article_id} data-attempt={event.attempt} data-verdict={event.verdict}>
            <time dateTime={event.timestamp}>{elapsed(event.elapsed_ms)}</time>
            <span className="timeline-stage">{STAGE_NAMES[event.stage]}{event.article_id && ` ${event.article_id}`}{event.attempt && ` · ${event.attempt}`}</span>
            <span>{event.message}</span>
          </li>
        ))}</ol> : <p>{waiting ? 'Submitted four URLs. Waiting for the API…' : 'Activity will appear here when you generate a newsletter.'}</p>}
      </div>
    </section>
  );
}

function IssueList({ issues }) {
  if (!issues?.length) return null;
  return <ul>{issues.map((issue, index) => (
    <li key={index}>{issue.source_ids?.length ? <strong>{issue.source_ids.join(', ')} · </strong> : null}{issue.detail}</li>
  ))}</ul>;
}

function RunFailure({ error }) {
  const stage = STAGE_NAMES[error.failed_stage];
  const details = [stage, error.attempt && `Attempt ${error.attempt}`, error.article_id, error.model,
    error.model_attempt > 1 && `Model call ${error.model_attempt}`, error.upstream_status && `HTTP ${error.upstream_status}`].filter(Boolean);
  return <div role="alert" className="error">
    <strong>Newsletter generation failed</strong>
    {details.length > 0 && <p className="error-context">{details.join(' · ')}</p>}
    <p>{error.message}</p>
    <IssueList issues={error.issues} />
  </div>;
}

function Newsletter({ newsletter, running }) {
  return (
    <section className="panel edition" aria-labelledby="newsletter-title" data-testid={newsletter ? 'approved-newsletter' : undefined}>
      <div className="panel-heading">
        <div><h2 id="newsletter-title">Newsletter</h2>{!newsletter && <p>{running ? 'The newsletter will appear after it passes review.' : 'Generate a newsletter to see the approved edition here.'}</p>}</div>
        {newsletter && <Status event={{ verdict: 'pass' }} />}
      </div>
      {newsletter && <article>
        <h3>{newsletter.headline}</h3>
        <p className="intro">{newsletter.introduction}</p>
        <div className="sections">{newsletter.sections.map((section, index) => <div key={index}>
          <h4>{section.heading}</h4><p>{section.body}</p>
          <div className="citations" aria-label="Cited source IDs">{[...new Set(section.source_ids)].map((id) => <span key={id}>{id}</span>)}</div>
        </div>)}</div>
        <div className="sources"><h4>Sources</h4><ul>{newsletter.sources.map((source) => (
          <li key={source.id}><span>{source.id}</span><a href={safeUrl(source.url)} target="_blank" rel="noreferrer">{source.title}</a></li>
        ))}</ul></div>
      </article>}
    </section>
  );
}

function App() {
  const [mode, setMode] = useState(DEFAULT_MODE);
  const [urls, setUrls] = useState(DEFAULT_MODE === 'mock' ? DEMO_URLS : Array(4).fill(''));
  const [requestId, setRequestId] = useState(null);
  const [runMode, setRunMode] = useState(null);
  const [events, setEvents] = useState([]);
  const [running, setRunning] = useState(false);
  const [elapsedMs, setElapsedMs] = useState(0);
  const [error, setError] = useState(null);
  const [approved, setApproved] = useState(null);
  const active = useRef(null);
  const started = useRef(0);
  const rendered = useRef(null);
  const lastFeedback = events.findLast((entry) => entry.stage === 'evaluator' && entry.verdict === 'revise');

  useEffect(() => () => active.current?.abort(), []);
  useEffect(() => {
    if (!running) return undefined;
    const clock = setInterval(() => setElapsedMs(performance.now() - started.current), 100);
    return () => clearInterval(clock);
  }, [running]);
  useEffect(() => {
    if (!approved || rendered.current === approved.id) return;
    rendered.current = approved.id;
    const ms = Math.round(performance.now() - started.current);
    setElapsedMs(ms);
    setEvents((history) => [...history, clientEvent(approved.id, new Date().toISOString(), ms, 'rendered', 'UI received and rendered the approved newsletter')]);
  }, [approved]);

  async function submit(event) {
    event.preventDefault();
    if (active.current) return;
    const controller = new AbortController();
    active.current = controller;
    started.current = performance.now();
    const submitted = new Date().toISOString();
    const stream = mode === 'mock' ? streamMock : streamApi;
    let id;
    let lastReview;
    let terminal = false;
    setRunning(true);
    setRequestId(null);
    setRunMode(null);
    setElapsedMs(0);
    setEvents([]);
    setError(null);
    setApproved(null);
    try {
      for await (const entry of stream(urls.map((url) => url.trim()), controller.signal)) {
        if (!entry?.request_id || !Number.isFinite(entry.elapsed_ms) || typeof entry.message !== 'string' ||
            !STAGE_NAMES[entry.stage] || (id && id !== entry.request_id)) {
          throw new Error('The API sent an invalid event or changed the request ID. Check the backend terminal and retry.');
        }
        if (!id) {
          id = entry.request_id;
          setRequestId(id);
          setEvents([clientEvent(id, submitted, 0, 'submitted', 'UI submitted four URLs')]);
        }
        setEvents((history) => [...history, entry]);
        if (entry.stage === 'api' && entry.status === 'received') setRunMode(entry.mode);
        if (entry.stage === 'evaluator' && entry.status === 'finished') lastReview = entry;
        if (entry.stage === 'api' && entry.status === 'failed') {
          setError(entry);
          terminal = true;
        }
        if (entry.stage === 'api' && entry.status === 'approved') {
          setApproved({ id, newsletter: checkApproval(entry, lastReview) });
          terminal = true;
        }
        if (terminal) break;
      }
      if (!terminal) throw new Error('The activity stream ended before a result arrived. Check the API terminal and retry.');
    } catch (failure) {
      if (!controller.signal.aborted) {
        setError({ message: failure.message });
        if (id) setEvents((history) => [...history, clientEvent(id, new Date().toISOString(),
          Math.round(performance.now() - started.current), 'failed', 'UI could not complete the request')]);
      }
    } finally {
      active.current = null;
      if (!controller.signal.aborted) {
        setElapsedMs(performance.now() - started.current);
        setRunning(false);
      }
    }
  }

  return (
    <>
      <header className="topbar"><div className="shell topbar-inner">
        <div className="brand"><span className="brand-mark" aria-hidden="true"><i /><i /><i /></span>Newsletter Lab</div>
        <label className="mode-control">Connection <select value={mode} disabled={running} onChange={(event) => setMode(event.target.value)}>
          <option value="mock">Mock replay</option><option value="live">Live API</option>
        </select></label>
      </div></header>
      <main className="shell">
        <div className="hero"><h1>AI Newsletter Generator</h1><p>Turn four articles into a newsletter with source citations and a visible review trail.</p></div>
        <div className="workspace">
          <section className="panel input-panel" aria-labelledby="sources-title">
            <div className="panel-heading"><div><h2 id="sources-title">Source articles</h2><p>{mode === 'mock' ? 'Replay a sample workflow with four demo articles.' : 'Enter four public article URLs, or load the fixtures for FastAPI demo mode.'}</p></div></div>
            <form onSubmit={submit}>
              <div className="form-fields">{ARTICLE_IDS.map((id, index) => (
                <label className="url-field" key={id} htmlFor={`url-${id}`}>
                  <span>Article {index + 1} <span className="source-id">{id}</span></span>
                  <input id={`url-${id}`} type="url" value={urls[index]} placeholder="https://example.org/article" required maxLength={2048} disabled={running}
                    onChange={(event) => setUrls((previous) => previous.map((value, position) => position === index ? event.target.value : value))} />
                </label>
              ))}</div>
              <div className="form-actions">
                <button type="submit" disabled={running}>{running ? 'Generating…' : 'Generate Newsletter'}</button>
                <button type="button" className="load-demo" disabled={running} onClick={() => setUrls(DEMO_URLS)}>Load demo URLs</button>
              </div>
            </form>
            {error && <RunFailure error={error} />}
            {!error?.issues?.length && lastFeedback?.issues?.length > 0 &&
              <details className="review-notes" open={Boolean(error) || undefined}>
                <summary>Review feedback · Attempt {lastFeedback.attempt}</summary><IssueList issues={lastFeedback.issues} />
              </details>}
          </section>
          <Activity events={events} requestId={requestId} elapsedMs={elapsedMs} running={running} runMode={runMode} error={error} />
        </div>
        <Newsletter newsletter={approved?.newsletter} running={running} />
      </main>
    </>
  );
}

createRoot(document.getElementById('root')).render(<App />);
