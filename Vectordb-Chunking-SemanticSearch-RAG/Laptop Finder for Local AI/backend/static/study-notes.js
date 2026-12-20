const lessons = {
  search: {
    title: 'Search the catalog',
    concept: 'Enter a workload in plain language or a laptop product code. The app sends the same query to three ways of ranking the same eligible passages.',
    tryIt: 'Start with KITE-S14-12. Ask the class which column gives the clearest evidence that it found that exact configuration.',
  },
  chunking: {
    title: 'Chunking strategy',
    concept: 'A chunk is the piece of a spec sheet that the app can retrieve. Markdown headings keep each section together. Fixed windows split at regular intervals and repeat some words at the edges.',
    tryIt: 'Run Chunk boundary with each strategy. Compare the source line ranges to see when a result contains text from two sections.',
  },
  filters: {
    title: 'Numeric filters',
    concept: 'Minimum dedicated VRAM is an inclusive lower limit on GPU memory. Maximum weight is an inclusive upper limit in kilograms. An empty field allows any value. All three methods rank only the laptops that pass both rules.',
    tryIt: 'Run Numeric filters, then clear both boxes and search the same phrase. Ask what changed in the eligible-laptop count.',
  },
  depth: {
    title: 'Results per method (K)',
    concept: 'Both sliders share one cutoff for the result columns and the scorecard. A setting of 3 means look at the first three ranked passages from each method. A method may have fewer passages to show.',
    tryIt: 'Run the presets once, then move K from 1 to 6. Check whether recall rises and compare what happens to precision as more slots are included.',
  },
  presets: {
    title: 'Teaching presets',
    concept: 'A preset fills in a prepared query and any filters. Exact SKU is the button label. It fills the query box with KITE-S14-12, the product code used in that exercise.',
    tryIt: 'Click Exact SKU and read the filled-in query aloud. Compare that result with a search for the literal words “Exact SKU”.',
  },
  results: {
    title: 'Top passages',
    concept: 'Each card is a retrieved passage, with its rank, laptop code, source file, and line range. A laptop can appear more than once if several of its passages are retrieved.',
    tryIt: 'Compare the SKU and matched passage at rank 1 in each column. Use the ranking inside each column to compare results.',
  },
  keyword: {
    title: 'Keyword search',
    concept: 'BM25 rewards shared query terms, especially uncommon terms. Higher scores rank first. The app keeps hyphenated SKU codes intact so an exact code can match.',
    tryIt: 'Search KITE-S14-12 with Markdown headings. The matching specifications passage contains that exact SKU.',
  },
  semantic: {
    title: 'Semantic search',
    concept: 'The app turns your query and each passage into vectors. Chroma compares their directions using cosine distance. Smaller distances rank first.',
    tryIt: 'Run Paraphrased workload. Look for a passage about offline transcription even though the query asks to turn a team huddle into searchable notes.',
  },
  hybrid: {
    title: 'Hybrid search',
    concept: 'Reciprocal Rank Fusion combines the positions earned in Keyword and Semantic. A passage gets more credit for a high rank and can receive credit from both lists. Higher fused scores rank first.',
    tryIt: 'Run SKU + workload and compare whether the passage about training moves up when keyword and semantic positions are combined.',
  },
  evaluation: {
    title: 'Preset evaluation',
    concept: 'Run all six presets and expand Judged passages to see the expected evidence. A hit requires the listed file, section, and excerpt. Overlapping chunks repeating the same judged evidence earn one credit.',
    measures: [
      ['Hit Rate@K', 'The share of presets that find at least one judged passage in the first K ranks.'],
      ['Precision@K', 'Judged passages found divided by K. Empty slots are counted in K. The summary averages the six preset scores.'],
      ['Recall@K', 'Judged passages found divided by the number judged relevant for that preset. The summary averages the six preset scores.'],
    ],
    tryIt: 'At K = 3, finding one of two judged passages gives a hit, 1/3 precision, and 1/2 recall. Change K to see why these measurements answer different questions.',
  },
  vectors: {
    title: 'Vector metrics',
    concept: 'This table compares three built-in vectors. Cosine similarity compares direction, dot product considers direction and length, and Euclidean distance measures how far apart the vector tips are. Read the bottom row to compare the resulting orders.',
    tryIt: 'Ask which candidate comes first by cosine, then by Euclidean distance. A vector can point in the same direction as the query and still end farther away.',
  },
};

export function initStudyNotes() {
  const panel = document.getElementById('study-notes');
  const title = document.getElementById('study-title');
  const content = document.getElementById('study-content');
  const triggers = [...document.querySelectorAll('[data-study]')];
  let activeTrigger;

  function add(tag, text) {
    const node = document.createElement(tag);
    node.textContent = text;
    content.append(node);
  }

  function close() {
    panel.hidden = true;
    activeTrigger?.setAttribute('aria-expanded', 'false');
    activeTrigger?.focus({ preventScroll: true });
    activeTrigger = null;
  }

  for (const trigger of triggers) {
    trigger.setAttribute('aria-controls', panel.id);
    trigger.setAttribute('aria-expanded', 'false');
    trigger.title = `Open study notes for ${lessons[trigger.dataset.study].title}`;
    trigger.addEventListener('click', () => {
      const lesson = lessons[trigger.dataset.study];
      activeTrigger?.setAttribute('aria-expanded', 'false');
      activeTrigger = trigger;
      trigger.setAttribute('aria-expanded', 'true');
      title.textContent = lesson.title;
      content.replaceChildren();
      add('p', lesson.concept);
      for (const [name, explanation] of lesson.measures ?? []) {
        add('h3', name);
        add('p', explanation);
      }
      add('h3', 'Try it in class');
      add('p', lesson.tryIt);
      panel.hidden = false;
      panel.scrollTop = 0;
      title.focus({ preventScroll: true });
    });
  }
  document.getElementById('study-close').addEventListener('click', close);
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !panel.hidden) close();
  });
}
