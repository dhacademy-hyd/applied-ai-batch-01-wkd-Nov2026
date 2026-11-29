export class ApiError extends Error {
  constructor(message, status = 0, code = 'request_failed', retryAfter = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.retryAfter = retryAfter;
  }
}

export function authHeaders(key, json = false) {
  return { ...(json ? { 'Content-Type': 'application/json' } : {}),
    ...(key ? { Authorization: `Bearer ${key}` } : {}) };
}

async function responseError(response) {
  let payload;
  try { payload = await response.json(); } catch { payload = {}; }
  let message = typeof payload.detail === 'string' ? payload.detail :
    response.status === 422 ? 'The API rejected the input. Use a nonblank ticket of 1–4000 characters.' :
    `The API returned HTTP ${response.status}.`;
  if (response.status === 429) message += ` Retry after ${response.headers.get('Retry-After') || 'a few'} seconds.`;
  return new ApiError(message, response.status, 'http_error', response.headers.get('Retry-After'));
}

export async function jsonRequest(path, { key = '', body, method, signal, fetcher = fetch } = {}) {
  const response = await fetcher(path, {
    method: method || (body === undefined ? 'GET' : 'POST'),
    headers: authHeaders(key, body !== undefined),
    ...(body !== undefined ? { body: JSON.stringify(body) } : {}), signal,
  });
  if (!response.ok) throw await responseError(response);
  return response.json();
}

// The reader handles partial UTF-8 sequences, split CRLFs, comments, and multiline data.
// `done` confirms success. An error or EOF without done means the draft is incomplete.
export async function consumeSSE(body, onEvent = () => {}) {
  if (!body) throw new ApiError('This browser did not receive a readable stream.');
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = '', eventName = '', data = [], textReceived = false;
  function dispatch() {
    if (!data.length) { eventName = ''; return null; }
    let payload;
    try { payload = JSON.parse(data.join('\n')); }
    catch { throw new ApiError('The server returned invalid SSE data.', 200, 'invalid_stream'); }
    const name = eventName || 'message';
    data = []; eventName = '';
    if (name === 'delta') {
      if (typeof payload.text !== 'string') throw new ApiError('Invalid text chunk.', 200, 'invalid_stream');
      textReceived ||= Boolean(payload.text.length);
    }
    if (name === 'done' && (!textReceived || typeof payload.policy_id !== 'string' ||
      typeof payload.review_required !== 'boolean' || payload.draft_only !== true)) {
      throw new ApiError('Invalid stream completion.', 200, 'invalid_stream');
    }
    onEvent(name, payload);
    if (name === 'error') throw new ApiError(payload.message || 'The stream failed. Discard the partial draft.',
      200, payload.code || 'stream_error');
    return name === 'done' ? payload : null;
  }
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let end;
      while ((end = buffer.indexOf('\n')) >= 0) {
        let line = buffer.slice(0, end);
        buffer = buffer.slice(end + 1);
        if (line.endsWith('\r')) line = line.slice(0, -1);
        if (!line) {
          const completion = dispatch();
          if (completion) return completion;
        } else if (line.startsWith('event:')) eventName = line.slice(6).trim();
        else if (line.startsWith('data:')) data.push(line.slice(5).replace(/^ /, ''));
      }
    }
    throw new ApiError('The stream ended without done. Discard the partial draft and retry.', 200, 'incomplete_stream');
  } finally {
    try { await reader.cancel(); } catch { /* The fetch may already be aborted. */ }
    reader.releaseLock();
  }
}

export async function streamRequest(path, { key, body, signal, onEvent, fetcher = fetch }) {
  const response = await fetcher(path, { method: 'POST', headers: authHeaders(key, true),
    body: JSON.stringify(body), signal });
  if (!response.ok) throw await responseError(response);
  if (!response.headers.get('Content-Type')?.includes('text/event-stream')) {
    throw new ApiError('The server did not return an SSE stream.', response.status, 'invalid_stream');
  }
  return consumeSSE(response.body, onEvent);
}
