import React, { useRef, useState } from "react";
import {
  CheckCircle2,
  ChevronRight,
  LoaderCircle,
  Play,
  Scale,
  Search,
} from "lucide-react";
import "./evaluation.css";

const metrics = {
  faithfulness: [
    "Faithfulness",
    "How many claims in the answer can the retrieved passages support? A high score can still leave the question partly unanswered.",
  ],
  context_recall: [
    "Context recall",
    "How much of the reference answer can the judge find in the retrieved passages?",
  ],
  context_precision: [
    "Context precision",
    "Do useful passages rank near the top? RAGAS averages precision at the ranks judged useful.",
  ],
  answer_relevancy: [
    "Answer relevancy",
    "RAGAS infers three questions from the answer and compares their embeddings with the original question. If the judge flags a noncommittal response, this score can be zero.",
  ],
  answer_correctness: [
    "Answer correctness",
    "How closely does the answer match the reference? This combines factual agreement (75%) with semantic similarity (25%).",
  ],
};
const percent = new Intl.NumberFormat("en", {
  style: "percent",
  maximumFractionDigits: 1,
});
const pending = (e) => ["starting", "queued", "running"].includes(e.state);
const retryable = (e) => ["partial", "failed"].includes(e.state);

// Keep results attached to their original request if the student switches runs.
export function useEvaluation(api, setResult, setHistory) {
  const active = useRef(new Set());
  return async (result) => {
    const id = result.request_id;
    if (active.current.has(id)) return;
    active.current.add(id);
    const apply = (report) => {
      const update = (h) =>
        h?.request_id === id ? { ...h, evaluation: report } : h;
      setResult(update);
      setHistory((list) => list.map(update));
    };
    let report = result.evaluation;
    const url = api + "/api/evaluations/" + encodeURIComponent(id);
    apply({ ...report, state: "starting", connectionError: false });
    try {
      let submit = !report.connectionError;
      do {
        const res = await fetch(
          url + (submit && retryable(report) ? "?retry=true" : ""),
          {
            method: submit ? "POST" : "GET",
            cache: "no-store",
            signal: AbortSignal.timeout(20000),
          },
        );
        if (res.status === 404) {
          apply({ ...report, state: "expired", connectionError: false });
          break;
        }
        if (!res.ok) throw Error();
        const next = await res.json();
        if (next.request_id !== id) throw Error();
        report = next;
        apply(report);
        submit = false;
        if (pending(report))
          await new Promise((resolve) => setTimeout(resolve, 1200));
      } while (pending(report));
    } catch {
      apply({ ...report, connectionError: true });
    } finally {
      active.current.delete(id);
    }
  };
}

function Delta({ score, previous }) {
  if (!Number.isFinite(score) || !Number.isFinite(previous)) return null;
  const d = Math.round(1000 * (score - previous)) / 10;
  return (
    <span className="ev-diff">
      {d > 0 ? "+" : ""}
      {d} pp
    </span>
  );
}

function Retrieval({ result, base }) {
  const { evaluation: e, top_k: k, mode } = result;
  const hits = e.hit_count,
    total = e.expected_doc_ids.length;
  if (mode === "llm")
    return (
      <p className="ev-note">
        LLM only skips retrieval. There are no document scores for this run.
      </p>
    );
  if (e.expected_abstention)
    return (
      <p className="ev-note">
        The benchmark expects missing information.{" "}
        {e.scores.abstention === 1
          ? "The model flagged a partial or insufficient answer. Check each claim."
          : e.scores.abstention === 0
            ? "The model did not flag the missing information."
            : "There are no target documents to score."}
      </p>
    );
  if (!total)
    return (
      <p className="ev-note">
        Custom question · No labeled documents. Use an unchanged library
        question to measure document recall.
      </p>
    );
  const rows = [
    ["hit_rate", "Hit rate", hits ? "At least one match" : "No matches"],
    ["precision_at_k", "Precision@" + k, hits + " matches / " + k + " slots"],
    ["recall_at_k", "Recall@" + k, hits + " of " + total + " expected"],
  ];
  return (
    <section>
      <h3>
        <Search size={16} />
        Document retrieval
      </h3>
      <div className="ev-grid">
        {rows.map(([id, label, help]) => (
          <div key={id}>
            <span>{label}</span>
            <div className="ev-figure">
              {percent.format(e.scores[id])}
              <Delta score={e.scores[id]} previous={base?.scores[id]} />
            </div>
            <small>{help}</small>
          </div>
        ))}
      </div>
      <p className="ev-note">
        {result.chunks.length} passages from {e.unique_documents} distinct
        documents. Each matching document counts once, even when several
        passages come from it.
      </p>
    </section>
  );
}

function Explanations({ name, details, jump }) {
  if (!details) return null;
  if (name === "answer_correctness") {
    return [
      ["FN", "Missing from answer"],
      ["FP", "Extra or conflicting claim"],
      ["TP", "Matches reference"],
    ].map(([type, label]) => (
      <div key={type} className="ev-verdicts">
        <strong>
          {label} · {details[type].length}
        </strong>
        {details[type].map((v, i) => (
          <div key={i}>
            <p>{v.statement}</p>
            <small>{v.reason}</small>
          </div>
        ))}
      </div>
    ));
  }
  if (name === "answer_relevancy")
    return (
      <div className="ev-verdicts">
        <strong>Inferred questions</strong>
        {details.map((v, i) => (
          <div key={i}>
            <p>{v.question}</p>
            {!!v.noncommittal && <small>Flagged as noncommittal</small>}
          </div>
        ))}
      </div>
    );
  const labels = {
    faithfulness: ["Unsupported", "Supported"],
    context_recall: ["Missing evidence", "Covered"],
    context_precision: ["Not useful", "Useful"],
  };
  return (
    <div className="ev-verdicts">
      {details.map((v, i) => {
        const ok = Boolean(v.verdict ?? v.attributed);
        return (
          <div key={i}>
            {name === "context_precision" && (
              <button type="button" className="cite" onClick={() => jump(i)}>
                E{i + 1}
              </button>
            )}
            <strong className={ok ? "ev-good" : "ev-warn"}>
              {labels[name][Number(ok)]}
            </strong>
            {v.statement && <p>{v.statement}</p>}
            <small>{v.reason}</small>
          </div>
        );
      })}
    </div>
  );
}

function Judge({ result, base, evaluate, jump }) {
  const e = result.evaluation;
  const busy = pending(e) && !e.connectionError;
  const finished = e.available.filter(
    (name) => Number.isFinite(e.scores[name]) || e.errors[name],
  ).length;
  const current = metrics[e.current]?.[0];
  const done = e.state === "complete";
  let status =
    "Uses paid OpenRouter calls with " +
    e.judge +
    " to grade this saved run. No new search or answer generation.";
  if (e.connectionError)
    status = "Lost contact with the evaluator. Reconnect to check this run.";
  else if (e.state === "expired")
    status = "The saved run expired. Run the query again.";
  else if (e.state === "unavailable")
    status =
      result.provider === "mock"
        ? "Offline mode · Start with OpenRouter to use the RAGAS judge."
        : "No judge metrics apply here. Try RAG with a library question.";
  else if (busy)
    status =
      (e.state === "queued"
        ? "Queued"
        : current
          ? "Scoring " + current.toLowerCase()
          : "Preparing judge") +
      " · " +
      finished +
      " of " +
      e.available.length +
      " finished";
  else if (done)
    status =
      "Judge · " +
      e.judge +
      " · Expand each metric to review the judge’s assessment.";
  else if (retryable(e))
    status =
      "Successful scores are saved. Retrying failed metrics uses paid OpenRouter calls.";
  return (
    <section>
      <div className="ev-header">
        <h3>
          <Scale size={17} />
          RAGAS evaluation
        </h3>
        {done ? (
          <span className="ev-complete">
            <CheckCircle2 size={15} />
            Evaluated · {(e.duration_ms / 1000).toFixed(1)} s
          </span>
        ) : (
          e.state !== "unavailable" &&
          e.state !== "expired" && (
            <button
              type="button"
              className="run"
              disabled={busy}
              onClick={() => evaluate(result)}
            >
              {busy ? (
                <LoaderCircle size={14} className="spin" />
              ) : (
                <Play size={13} />
              )}
              {e.connectionError
                ? "Reconnect"
                : busy
                  ? "Evaluating…"
                  : retryable(e)
                    ? "Retry failed metrics"
                    : "Run RAGAS evaluation"}
            </button>
          )
        )}
      </div>
      <p className="ev-note" role="status">
        {status}
      </p>
      <div className="ev-list">
        {Object.entries(metrics).map(([name, [title, description]]) => {
          const score = e.scores[name];
          const failed = e.errors[name];
          const note =
            e.skipped[name] ||
            (failed
              ? "Check error"
              : busy
                ? e.current === name
                  ? "Scoring…"
                  : "Waiting"
                : "Not scored");
          return (
            <details key={name}>
              <summary>
                <span className="ev-name">
                  <ChevronRight size={15} />
                  {title}
                </span>
                {Number.isFinite(score) ? (
                  <>
                    <span aria-hidden="true" className="ev-track">
                      <i
                        style={{
                          width: Math.min(100, Math.max(0, score * 100)) + "%",
                        }}
                      />
                    </span>
                    <span className="ev-score">
                      {percent.format(score)}
                      <Delta score={score} previous={base?.scores[name]} />
                    </span>
                  </>
                ) : (
                  <small className={failed ? "ev-warn" : ""}>{note}</small>
                )}
              </summary>
              <div className="ev-explain">
                <p>{description}</p>
                {failed && <p className="ev-warn">{failed}</p>}
                <Explanations
                  name={name}
                  details={e.details[name]}
                  jump={(i) => jump(result.chunks[i].id)}
                />
              </div>
            </details>
          );
        })}
      </div>
      {Object.keys(e.errors).length > 0 && (
        <p role="alert" className="ev-warn">
          {[...new Set(Object.values(e.errors))].join(" ")}
        </p>
      )}
    </section>
  );
}

export function Evaluation({ result, history, evaluate, jump }) {
  const [baseline, setBaseline] = useState("");
  const e = result.evaluation;
  if (!e)
    return (
      <p className="error">
        Restart the updated backend and run a new query to enable evaluation.
      </p>
    );
  const others = history.filter(
    (h) =>
      h.request_id !== result.request_id &&
      h.question === result.question &&
      h.provider === result.provider &&
      h.mode === result.mode &&
      h.evaluation,
  );
  const base = others.find((h) => h.request_id === baseline)?.evaluation;
  return (
    <div className="evaluation">
      <div className="ev-meta">
        <span>
          {e.benchmark_id || "Custom question"} · {result.strategy} ·{" "}
          {result.ranker} · k=
          {result.top_k}
        </span>
        {others.length > 0 && (
          <label>
            Compare with
            <select
              aria-label="Compare with another run"
              value={baseline}
              onChange={(ev) => setBaseline(ev.target.value)}
            >
              <option value="">No comparison</option>
              {others.map((h) => (
                <option value={h.request_id} key={h.request_id}>
                  {h.strategy} · {h.ranker} · k=
                  {h.top_k} · {h.request_id.slice(0, 6)}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>
      {base && (
        <p className="ev-note">
          Changes show this run minus the selected run in percentage points
          (pp). Only shared scores are compared.
        </p>
      )}
      <Retrieval result={result} base={base} />
      <Judge result={result} base={base} evaluate={evaluate} jump={jump} />
      {(result.answer || e.reference) && (
        <details className="ev-review">
          <summary>
            {e.reference && result.answer
              ? "Compare generated and reference answers"
              : e.reference
                ? "Reference answer"
                : "Generated answer"}
          </summary>
          {result.answer && (
            <>
              <h4>Generated answer</h4>
              <p>{result.answer}</p>
            </>
          )}
          {e.reference && (
            <>
              <h4>Benchmark reference · {e.benchmark_id}</h4>
              <p>{e.reference}</p>
            </>
          )}
        </details>
      )}
    </div>
  );
}
