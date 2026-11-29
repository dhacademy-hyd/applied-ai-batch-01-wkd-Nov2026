import test from 'node:test';
import assert from 'node:assert/strict';
import { authHeaders, jsonRequest, streamRequest, consumeSSE } from './api.js';

const metadata = { policy_id: 'LOGIN-001', review_required: true, draft_only: true };
const frame = (name, payload) => `event: ${name}\r\ndata: ${JSON.stringify(payload)}\r\n\r\n`;
function byteStream(text, step = 3) {
  const bytes = new TextEncoder().encode(text);
  let offset = 0;
  return new ReadableStream({ pull(controller) {
    if (offset >= bytes.length) return controller.close();
    controller.enqueue(bytes.slice(offset, offset + step)); offset += step;
  } });
}

test('auth header is omitted for the intentional anonymous request', () => {
  assert.deepEqual(authHeaders(''), {});
  assert.equal(authHeaders('classroom').Authorization, 'Bearer classroom');
});
test('JSON POST authenticates and serializes the actual API payload', async () => {
  const body = { text: 'Synthetic ticket' };
  const result = await jsonRequest('/tickets/triage', { key: 'classroom', body,
    fetcher: async (path, options) => {
      assert.equal(path, '/tickets/triage'); assert.equal(options.method, 'POST');
      assert.equal(options.headers.Authorization, 'Bearer classroom');
      assert.deepEqual(JSON.parse(options.body), body);
      return new Response(JSON.stringify({ category: 'login' }));
    } });
  assert.equal(result.category, 'login');
});
for (const status of [401, 403, 422, 429, 502, 504]) {
  test(`HTTP ${status} is a visible error, even when fetch resolves`, async () => {
    await assert.rejects(() => jsonRequest('/tickets/triage', { fetcher: async () =>
      new Response(JSON.stringify({ detail: 'Safe message' }), { status, headers: { 'Retry-After': '12' } }) }),
    error => error.status === status && error.message.includes('Safe message'));
  });
}
test('stream parses comments, split CRLF, split UTF-8, and named events', async () => {
  const events = [];
  const data = ': keepalive\r\n\r\n' + frame('delta', { text: 'café ' }) +
    frame('delta', { text: 'ready' }) + frame('done', metadata);
  const completion = await consumeSSE(byteStream(data, 1), (name, payload) => events.push([name, payload]));
  assert.equal(events.filter(([name]) => name === 'delta').map(([, p]) => p.text).join(''), 'café ready');
  assert.deepEqual(completion, metadata);
});
test('stream supports multiline JSON data', async () => {
  const text = 'event: delta\ndata: {"text":\ndata: "hello"}\n\n' + frame('done', metadata);
  assert.deepEqual(await consumeSSE(byteStream(text)), metadata);
});
test('SSE provider errors reject with their sanitized message and code', async () => {
  const text = frame('delta', { text: 'partial' }) + frame('error', { code: 'provider_timeout', message: 'Timed out.' });
  await assert.rejects(() => consumeSSE(byteStream(text)), e => e.code === 'provider_timeout');
});
test('EOF without done is never treated as a completed draft', async () => {
  await assert.rejects(() => consumeSSE(byteStream(frame('delta', { text: 'partial' }))),
    e => e.code === 'incomplete_stream');
});
test('invalid JSON and empty completion reject', async () => {
  await assert.rejects(() => consumeSSE(byteStream('event: delta\ndata: nope\n\n')));
  await assert.rejects(() => consumeSSE(byteStream(frame('done', metadata))));
});
test('the reader cancels its upstream body at terminal completion', async () => {
  let cancelled = false;
  const stream = new ReadableStream({ start(c) {
    c.enqueue(new TextEncoder().encode(frame('delta', { text: 'one' }) + frame('done', metadata)));
  }, cancel() { cancelled = true; } });
  await consumeSSE(stream);
  assert.equal(cancelled, true);
});
test('a pre-stream failure retains its actual HTTP status', async () => {
  await assert.rejects(() => streamRequest('/tickets/reply/stream', { key: 'key', body: {},
    fetcher: async () => new Response(JSON.stringify({ detail: 'Timed out.' }), { status: 504 }) }),
    e => e.status === 504);
});
test('abort signals reach fetch for cancelling an in-flight stream', async () => {
  const controller = new AbortController(); controller.abort();
  await assert.rejects(() => streamRequest('/tickets/reply/stream', {
    key: 'key', body: {}, signal: controller.signal,
    fetcher: async (_, options) => { assert.equal(options.signal.aborted, true);
      throw new DOMException('Cancelled', 'AbortError'); },
  }), e => e.name === 'AbortError');
});
