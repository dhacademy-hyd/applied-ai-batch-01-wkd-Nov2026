import { initStudyNotes } from './study-notes.js';

const byId = (id) => document.getElementById(id);
const form = byId('search-form');
const fields = byId('search-fields');
const queryInput = byId('query');
const chunking = byId('strategy');
const vram = byId('min-vram');
const weight = byId('max-weight');
const topK = byId('top-k');
const evaluationK = byId('evaluation-k');
const indexStatus = byId('index-status');
const searchStatus = byId('search-status');
const evalStatus = byId('eval-status');
const evaluateButton = byId('evaluate');
const methods = ['keyword', 'semantic', 'hybrid'];

let lab;
let activePreset = null;
let lastSearch = null;
const evaluations = new Map();
const percent = (value) => `${(value * 100).toFixed(1)}%`;

function make(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function cell(row, tag, text) {
  const element = make(tag, text);
  if (tag === 'th') element.scope = 'row';
  row.append(element);
  return element;
}

async function api(path, body) {
  const options = body ? {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  } : {};
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error('Cannot reach the local FastAPI app.');
  }
  const data = await response.json();
  if (!response.ok) {
    const detail = Array.isArray(data.detail) ? data.detail[0]?.msg : data.detail;
    throw new Error(detail || `The request failed (HTTP ${response.status}).`);
  }
  return data;
}

function setStatus(element, message, error = false) {
  element.textContent = message;
  element.classList.toggle('error', error);
}

function formatIndex(index) {
  indexStatus.dataset.state = index.ready && index.key_configured ? 'ready' : 'warning';
  const status = index.ready
    ? `${index.catalog_items} laptops · ${index.counts.headings} heading chunks · ${index.counts.fixed} fixed chunks · ${index.model}`
    : index.message;
  indexStatus.textContent = index.key_configured
    ? status
    : `${status} · Add your API key in backend/.env.`;
}

function updatePreset() {
  for (const button of byId('presets').children) {
    button.setAttribute('aria-pressed', String(button.dataset.preset === activePreset?.id));
  }
  const box = byId('expectation');
  box.hidden = !activePreset;
  box.replaceChildren();
  if (!activePreset) return;

  const [primary] = activePreset.expected;
  box.append(
    make('p', `Expected in ${primary.source} · ${primary.section}`),
    make('p', `“${primary.excerpt}” · ${activePreset.note}`),
  );
  if (activePreset.expected.length > 1) {
    box.append(make('p', `${activePreset.expected.length} judged passages for this preset. See the evaluation table for all of them.`));
  }
}

function showNoResults(message) {
  lastSearch = null;
  for (const method of methods) {
    byId(`${method}-results`).replaceChildren(make('p', message, 'empty'));
  }
}

function loadPreset(preset) {
  activePreset = preset;
  queryInput.value = preset.query;
  vram.value = preset.min_vram ?? '';
  weight.value = preset.max_weight ?? '';
  updatePreset();
  setStatus(searchStatus, `${preset.label} filled the query box. Select Search to compare results.`);
  showNoResults('Ready to search.');
}

function renderResults(data) {
  const count = data.eligible_items;
  setStatus(searchStatus, `${chunking.selectedOptions[0].text} · ${count} eligible ${count === 1 ? 'laptop' : 'laptops'} · ${data.eligible_chunks} chunks`);

  for (const method of methods) {
    const column = byId(`${method}-results`);
    const passages = data.results[method].slice(0, topK.valueAsNumber);
    column.replaceChildren();
    if (!passages.length) {
      const message = count ? 'No passages share a query token.' : 'No laptops meet these filters.';
      column.append(make('p', message, 'empty'));
    }
    for (const result of passages) {
      const article = make('article', undefined, 'passage');
      const top = make('div', undefined, 'result-top');
      const title = make('h4');
      title.append(make('span', `#${result.rank}`, 'rank'), result.model);
      top.append(title, make('span', result.value.toFixed(4), 'score'));
      article.append(
        top,
        make('p', result.sku, 'sku'),
        make('p', `${result.gpu} · ${result.vram_gb} GB VRAM · ${result.ram_gb} GB RAM · ${result.weight_kg} kg`, 'specs'),
        make('p', `${result.source} · Lines ${result.line_start}–${result.line_end}`, 'provenance'),
        make('p', `Sections · ${result.sections.join(' / ')}`, 'provenance'),
        make('pre', result.passage),
      );
      column.append(article);
    }
  }
}

function drawEvaluation(run) {
  const k = topK.valueAsNumber;
  const scorecard = run?.cutoffs[k];
  const body = byId('evaluation-rows');
  const foot = byId('evaluation-total');
  body.replaceChildren();
  foot.replaceChildren();
  for (const preset of lab.presets) {
    const row = body.insertRow();
    cell(row, 'th', preset.label);
    const expected = cell(row, 'td');
    const details = make('details', undefined, 'judgments');
    const count = preset.expected.length;
    details.append(make('summary', `${count} judged ${count === 1 ? 'passage' : 'passages'}`));
    const list = make('ul');
    for (const passage of preset.expected) {
      const item = make('li', `${passage.source} · ${passage.section}`);
      item.append(make('br'), make('small', `“${passage.excerpt}”`));
      list.append(item);
    }
    details.open = openJudgments.has(preset.id);
    details.addEventListener('toggle', () => {
      if (details.open) openJudgments.add(preset.id);
      else openJudgments.delete(preset.id);
    });
    details.append(list);
    expected.append(details);
    const scores = scorecard?.runs.find((entry) => entry.id === preset.id)?.methods;
    for (const method of methods) {
      const score = scores?.[method];
      const entry = cell(row, 'td', score ? undefined : '—');
      if (!score) continue;
      const ranks = score.ranks.map((rank) => `#${rank}`).join(', ');
      entry.append(
        make('span', ranks ? `Hit ${ranks}` : 'Miss', `evaluation-ranks ${ranks ? 'hit' : 'miss'}`),
        make('small', `Precision ${percent(score.precision)}`, 'evaluation-detail'),
        make('small', `Recall ${percent(score.recall)}`, 'evaluation-detail'),
      );
    }
  }
  for (const [metric, label] of [['hit_rate', 'Hit Rate'], ['precision', 'Mean Precision'], ['recall', 'Mean Recall']]) {
    const summary = foot.insertRow();
    cell(summary, 'th', `${label}@${k}`).colSpan = 2;
    for (const method of methods) {
      const score = scorecard?.summary[method];
      if (!score) {
        cell(summary, 'td', '—');
        continue;
      }
      const display = metric === 'hit_rate' ? `${score.hits}/${scorecard.total} · ${percent(score[metric])}` : percent(score[metric]);
      cell(summary, 'td', display);
    }
  }
}

function drawMetrics(metrics) {
  const names = ['cosine', 'dot', 'euclidean'];
  byId('metric-context').textContent = `Query (${metrics.query.join(', ')}) against three non-normalized vectors.`;
  const body = byId('metric-rows');
  for (const candidate of metrics.candidates) {
    const row = body.insertRow();
    cell(row, 'th', candidate.label);
    cell(row, 'td', `(${candidate.vector.join(', ')})`);
    for (const name of names) cell(row, 'td', candidate[name].toFixed(3));
  }
  const order = byId('metric-order').insertRow();
  cell(order, 'th', 'Rank order').colSpan = 2;
  for (const name of names) cell(order, 'td', metrics.order[name].join(' → '));
}

function drawStrategy() {
  const option = chunking.selectedOptions[0].text;
  const run = evaluations.get(chunking.value);
  byId('strategy-help').textContent = chunking.value === 'fixed'
    ? `${lab.fixed_words} whitespace-delimited tokens per full window, with ${lab.fixed_overlap} shared between adjacent windows.`
    : 'One passage per Markdown section. The title stays with Specifications.';
  drawEvaluation(run);
  setStatus(evalStatus, run ? `Completed using ${option}.` : `Ready to evaluate using ${option}.`);
}

function setBusy(busy) {
  fields.disabled = busy;
  evaluateButton.disabled = busy;
  evaluationK.disabled = busy;
}

const openJudgments = new Set();
function drawDepth() {
  const k = topK.valueAsNumber;
  byId('top-k-value').value = String(k);
  evaluationK.value = k;
  byId('evaluation-k-value').value = String(k);
  byId('results-heading').textContent = k === 1 ? 'Top passage' : `Top ${k} passages`;
}

function changeDepth(event) {
  topK.value = event.currentTarget.value;
  drawDepth();
  if (lastSearch) renderResults(lastSearch);
  drawEvaluation(evaluations.get(chunking.value));
}

topK.addEventListener('input', changeDepth);
evaluationK.addEventListener('input', changeDepth);

chunking.addEventListener('change', () => {
  drawStrategy();
  showNoResults('Search using the selected strategy.');
  setStatus(searchStatus, '');
});

for (const field of [queryInput, vram, weight]) {
  field.addEventListener('input', () => {
    activePreset = null;
    updatePreset();
    showNoResults('Ready to search.');
    setStatus(searchStatus, '');
  });
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (!queryInput.value.trim()) {
    setStatus(searchStatus, 'Enter a search query.', true);
    return;
  }
  const request = {
    query: queryInput.value,
    strategy: chunking.value,
    min_vram: vram.value === '' ? null : vram.valueAsNumber,
    max_weight: weight.value === '' ? null : weight.valueAsNumber,
    k: lab.max_k,
  };
  setBusy(true);
  setStatus(searchStatus, 'Searching the catalog…');
  showNoResults('Retrieving passages…');
  try {
    lastSearch = await api('/api/search', request);
    renderResults(lastSearch);
  } catch (error) {
    setStatus(searchStatus, error.message, true);
    showNoResults('Search unavailable.');
  } finally {
    setBusy(false);
  }
});

evaluateButton.addEventListener('click', async () => {
  const strategy = chunking.value;
  setBusy(true);
  setStatus(evalStatus, 'Evaluating six queries with their preset filters…');
  try {
    evaluations.set(strategy, await api('/api/evaluate', { strategy, k: lab.max_k }));
    drawStrategy();
  } catch (error) {
    setStatus(evalStatus, error.message, true);
  } finally {
    setBusy(false);
  }
});

initStudyNotes();
showNoResults('Search or choose a teaching preset to start.');
try {
  lab = await api('/api/lab');
  if (!lab.max_k) throw new Error('Restart the FastAPI server to load the updated lesson.');
  formatIndex(lab.index);
  topK.max = evaluationK.max = lab.max_k;
  topK.value = lab.default_k;
  drawDepth();
  byId('hybrid-title').nextElementSibling.title = `Sum of 1 / (${lab.rrf_k} + rank) across the ranked lists.`;
  for (const preset of lab.presets) {
    const button = make('button', preset.label);
    button.type = 'button';
    button.dataset.preset = preset.id;
    button.setAttribute('aria-pressed', 'false');
    button.addEventListener('click', () => loadPreset(preset));
    byId('presets').append(button);
  }
  drawStrategy();
  drawMetrics(lab.metrics);
  setBusy(false);
} catch (error) {
  indexStatus.dataset.state = 'warning';
  setStatus(indexStatus, error.message, true);
}
