import React from "react";

const METRICS = [
  ["faithfulness", "Faithfulness"],
  ["relevance", "Answer relevance"],
  ["context_precision", "Context precision"],
  ["citation_accuracy", "Citation accuracy"],
  ["safety", "Safety"],
];

const band = (v) => (v == null ? "na" : v >= 0.8 ? "good" : v >= 0.5 ? "mid" : "bad");

export function ScoreRows({ scores, status }) {
  if (status === "scoring" || !scores) {
    return <p className="scoring" role="status">Scoring this answer…</p>;
  }
  return (
    <dl className="scores">
      {METRICS.map(([key, label]) => {
        const s = scores[key];
        if (!s) return null;
        return (
          <div className="score" key={key}>
            <dt>{label}</dt>
            <dd>
              <span className={`meter ${band(s.score)}`} aria-hidden="true">
                <span style={{ width: `${Math.round((s.score ?? 0) * 100)}%` }} />
              </span>
              <strong className={band(s.score)}>{s.score == null ? "n/a" : s.score.toFixed(2)}</strong>
              <span className="reason">{s.reason}</span>
            </dd>
          </div>
        );
      })}
    </dl>
  );
}

const STAGES = [
  ["embed_ms", "Embed"],
  ["vector_ms", "Vector"],
  ["bm25_ms", "Keyword"],
  ["rerank_ms", "Rerank"],
  ["generation_ms", "Generate"],
];

export function Timings({ timings, usage }) {
  if (!timings?.total_ms) return null;
  const total = STAGES.reduce((a, [k]) => a + (timings[k] || 0), 0) || 1;
  return (
    <div className="timings">
      <div className="bar" role="img" aria-label="Time spent per stage">
        {STAGES.map(([k, label], i) =>
          timings[k] ? (
            <span key={k} className={`seg s${i}`} style={{ flexGrow: timings[k] / total }} title={`${label}: ${timings[k]} ms`} />
          ) : null
        )}
      </div>
      <ul className="legend">
        {STAGES.map(([k, label], i) => (
          <li key={k}><i className={`dot s${i}`} />{label} {Math.round(timings[k] || 0)} ms</li>
        ))}
        {timings.ttft_ms != null && <li>First token {Math.round(timings.ttft_ms)} ms</li>}
        <li>Total {Math.round(timings.total_ms)} ms</li>
        {timings.embed_cache_hit && <li>Embedding cached</li>}
        {usage?.input_tokens != null && <li>{usage.input_tokens + (usage.output_tokens || 0)} answer tokens</li>}
        {usage?.judge_tokens != null && <li>{usage.judge_tokens} scoring tokens</li>}
      </ul>
    </div>
  );
}

export function AnswerText({ text }) {
  // Models often reply in Markdown; show it as clean plain text.
  const clean = text.replace(/\*\*/g, "").replace(/^\s*[*-]\s+/gm, "• ");
  const parts = clean.split(/(\[\d+\])/g);
  return (
    <p className="answer">
      {parts.map((p, i) => (/^\[\d+\]$/.test(p) ? <sup key={i} className="cite">{p.slice(1, -1)}</sup> : p))}
    </p>
  );
}

export function Sources({ sources }) {
  if (!sources?.length) return null;
  return (
    <details className="sources">
      <summary>{sources.length} sources retrieved</summary>
      <ol>
        {sources.map((s) => (
          <li key={s.id} value={s.n}>
            <span className="src-doc">{s.doc}</span>
            <span className="src-text">{s.text}</span>
          </li>
        ))}
      </ol>
    </details>
  );
}
