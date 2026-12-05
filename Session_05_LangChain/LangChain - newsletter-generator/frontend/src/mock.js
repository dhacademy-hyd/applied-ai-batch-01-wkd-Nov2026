const ARTICLES = [
  ['night-bus', 'Late-night bus pilot', 'Transit after hours', 'Morrow Transit plans a six-week Friday and Saturday late-night bus pilot starting October 16. The pilot has not started.'],
  ['seed-library', 'Seed library opens', 'Seeds to share', 'Juniper Library opened its seed library on September 12. Visitors can take up to three packets per visit.'],
  ['river-sensors', 'Three river sensors deployed', 'River monitoring', 'Researchers deployed three river sensors on September 9. The first public readings will follow two weeks of calibration.'],
  ['repair-clinic', 'September repair clinic', 'Repair in numbers', 'The Civic Tool Shed logged 47 items at its September repair clinic. Volunteers repaired 31 during the event.'],
];

export const ARTICLE_IDS = ARTICLES.map((_, index) => `A${index + 1}`);
export const DEMO_URLS = ARTICLES.map(([slug]) => `https://newsletter.example/articles/${slug}`);

const issue = { detail: 'Describe the bus pilot as planned and give its scheduled start date.', source_ids: ['A1'] };

function approvedSample() {
  return {
    headline: 'The Community Brief',
    introduction: 'Four local updates on transit, shared resources, river monitoring and repair.',
    sections: ARTICLES.map(([, , heading, body], index) => ({ heading, body, source_ids: [ARTICLE_IDS[index]] })),
    sources: ARTICLES.map(([slug, title], index) => ({
      id: ARTICLE_IDS[index], title, url: new URL(`./demo-articles/${slug}.html`, window.location.href).href,
    })),
  };
}

function wait(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal.aborted) return reject(signal.reason);
    const timer = setTimeout(() => {
      signal.removeEventListener('abort', abort);
      resolve();
    }, ms);
    function abort() {
      clearTimeout(timer);
      reject(signal.reason);
    }
    signal.addEventListener('abort', abort, { once: true });
  });
}

export async function* streamMock(urls, signal) {
  const requestId = `mock-${crypto.randomUUID()}`;
  const start = performance.now();
  const event = (stage, status, message, fields = {}) => ({
    request_id: requestId, timestamp: new Date().toISOString(), elapsed_ms: Math.round(performance.now() - start),
    stage, status, message, ...fields,
  });

  await wait(80, signal);
  yield event('api', 'received', 'Mock API received the request', { mode: 'mock' });
  for (const [index, article_id] of ARTICLE_IDS.entries()) {
    yield event('fetch', 'started', 'Fetching article', { article_id });
    await wait(125, signal);
    if (urls[index] !== DEMO_URLS[index]) {
      const message = 'Load the demo URLs to replay a sample, or choose Live API to use your own sources.';
      yield event('fetch', 'failed', message, { article_id });
      yield event('api', 'failed', `${article_id}: ${message}`, { article_id, failed_stage: 'fetch', code: 'article_fetch_failed' });
      return;
    }
    yield event('fetch', 'finished', 'Article text extracted', { article_id });
  }

  for (const article_id of ARTICLE_IDS) yield event('summary', 'started', 'Summarizing article', { article_id });
  for (const article_id of ['A2', 'A4', 'A1', 'A3']) {
    await wait(250, signal);
    yield event('summary', 'finished', 'Summary ready', { article_id });
  }

  for (const attempt of [1, 2]) {
    yield event('writer', 'started', attempt === 1 ? 'Writing first draft' : 'Revising the draft', { attempt });
    await wait(450, signal);
    yield event('writer', 'finished', attempt === 1 ? 'First draft ready' : 'Draft revised', { attempt });
    yield event('evaluator', 'started', 'Checking claims and citations', { attempt });
    await wait(460, signal);
    const verdict = attempt === 1 ? 'revise' : 'pass';
    yield event('evaluator', 'finished', attempt === 1 ? 'Revision requested' : 'Approved', {
      attempt, verdict, issues: attempt === 1 ? [issue] : [],
    });
  }
  yield event('api', 'approved', 'API sent the approved newsletter', { attempt: 2, newsletter: approvedSample() });
}
