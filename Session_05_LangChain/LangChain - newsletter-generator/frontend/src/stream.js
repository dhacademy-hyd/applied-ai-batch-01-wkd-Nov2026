const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/+$/, '');

export async function* streamApi(urls, signal) {
  const response = await fetch(`${API_BASE}/api/newsletter`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/x-ndjson' },
    body: JSON.stringify({ urls }),
    signal,
  }).catch((error) => {
    if (signal.aborted) throw error;
    throw new Error(`Could not connect to FastAPI at ${API_BASE}. Start the backend and check VITE_API_BASE_URL and FRONTEND_ORIGINS.`);
  });

  if (!response.ok) throw new Error(`FastAPI returned HTTP ${response.status}. Check the backend terminal and retry.`);
  if (!response.body || !response.headers.get('content-type')?.includes('application/x-ndjson')) {
    throw new Error('FastAPI did not return an NDJSON stream. Check the POST /api/newsletter route.');
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffered = '';
  try {
    while (true) {
      const { value, done } = await reader.read();
      buffered += decoder.decode(value, { stream: !done });
      const lines = buffered.split('\n');
      buffered = lines.pop();
      for (const line of lines) {
        if (line.trim()) yield parseEvent(line);
      }
      if (done) {
        if (buffered.trim()) yield parseEvent(buffered);
        break;
      }
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}

function parseEvent(line) {
  try {
    return JSON.parse(line);
  } catch {
    throw new Error('FastAPI sent an unreadable event. Check the backend terminal and retry.');
  }
}
