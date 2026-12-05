import React, { useCallback, useEffect, useRef, useState } from "react";
import { ask, deleteDoc, getHistory, getStats, getTx, listDocs, uploadDoc } from "./api.js";
import { AnswerText, ScoreRows, Sources, Timings } from "./components.jsx";

export default function App() {
  const [tab, setTab] = useState("ask");
  const [docs, setDocs] = useState([]);
  const [items, setItems] = useState([]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const fileRef = useRef(null);

  const refreshDocs = useCallback(() => listDocs().then(setDocs).catch(() => setNote("Cannot reach the backend on port 8000.")), []);
  useEffect(() => { refreshDocs(); }, [refreshDocs]);

  const patch = (id, change) => setItems((xs) => xs.map((x) => (x.id === id ? { ...x, ...change } : x)));

  async function poll(id) {
    for (let i = 0; i < 60; i++) {
      await new Promise((r) => setTimeout(r, 1200));
      const tx = await getTx(id);
      if (tx.status !== "scoring") return patch(id, { scores: tx.scores, status: tx.status, usage: tx.usage });
    }
  }

  async function submit(e) {
    e.preventDefault();
    const question = q.trim();
    if (!question || busy) return;
    setQ(""); setBusy(true); setNote("");
    const local = "pending-" + Date.now();
    setItems((xs) => [{ id: local, question, answer: "", sources: [], status: "streaming" }, ...xs]);
    let realId = local;
    try {
      await ask(question, (ev, d) => {
        if (ev === "meta") {
          const from = realId;
          realId = d.id;
          setItems((xs) => xs.map((x) => (x.id === from ? { ...x, id: d.id, sources: d.sources, timings: d.timings } : x)));
        } else if (ev === "token") {
          const id = realId;
          setItems((xs) => xs.map((x) => (x.id === id ? { ...x, answer: x.answer + d.t } : x)));
        } else if (ev === "done") {
          patch(realId, { timings: d.timings, usage: d.usage, status: "scoring" });
          poll(realId);
        } else if (ev === "error") {
          patch(realId, { status: "error", answer: "Something went wrong: " + d.message });
        }
      });
    } catch (err) {
      patch(realId, { status: "error", answer: "Request failed: " + err.message });
    } finally {
      setBusy(false);
    }
  }

  async function onUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setNote(`Indexing ${file.name}…`);
    try {
      const r = await uploadDoc(file);
      setNote(`Indexed ${r.name} as ${r.chunks} chunks.`);
      refreshDocs();
    } catch (err) {
      setNote(err.message);
    }
    e.target.value = "";
  }

  return (
    <div className="shell">
      <aside className="side">
        <h1>RAGLens</h1>
        <p className="tag">Every answer, scored as it is given.</p>

        <h2>Documents</h2>
        <button className="btn" onClick={() => fileRef.current?.click()}>Upload PDF or text</button>
        <input ref={fileRef} type="file" accept=".pdf,.txt,.md" onChange={onUpload} hidden />
        {docs.length === 0 && <p className="empty">No documents yet. Upload one to start asking.</p>}
        <ul className="docs">
          {docs.map((d) => (
            <li key={d.name}>
              <span title={d.name}>{d.name}<small>{d.chunks} chunks</small></span>
              <button className="x" aria-label={`Remove ${d.name}`} onClick={() => deleteDoc(d.name).then(refreshDocs)}>Remove</button>
            </li>
          ))}
        </ul>
        {note && <p className="note" role="status">{note}</p>}

        <nav className="tabs">
          <button className={tab === "ask" ? "on" : ""} onClick={() => setTab("ask")}>Ask</button>
          <button className={tab === "history" ? "on" : ""} onClick={() => setTab("history")}>History</button>
        </nav>
      </aside>

      <main className="main">
        {tab === "ask" ? (
          <>
            <form className="ask" onSubmit={submit}>
              <label htmlFor="q">Question about your documents</label>
              <div className="row">
                <input id="q" value={q} onChange={(e) => setQ(e.target.value)} placeholder="What is the notice period in the contract?" autoComplete="off" />
                <button className="btn primary" disabled={busy || !q.trim()}>{busy ? "Answering…" : "Ask"}</button>
              </div>
            </form>
            {items.length === 0 && <p className="empty big">Ask a question. The answer appears first, and its scores fill in underneath a few seconds later.</p>}
            {items.map((x) => (
              <article className="tx" key={x.id}>
                <h3>{x.question}</h3>
                <AnswerText text={x.answer || "…"} />
                <Sources sources={x.sources} />
                {x.status !== "error" && x.status !== "streaming" && <ScoreRows scores={x.scores} status={x.status} />}
                <Timings timings={x.timings} usage={x.usage} />
              </article>
            ))}
          </>
        ) : (
          <History />
        )}
      </main>
    </div>
  );
}

function History() {
  const [rows, setRows] = useState(null);
  const [stats, setStats] = useState(null);
  useEffect(() => { getHistory().then(setRows); getStats().then(setStats); }, []);
  if (!rows) return <p className="empty big">Loading…</p>;
  const fmt = (v) => (v == null ? "n/a" : v.toFixed(2));
  return (
    <section>
      {stats && (
        <div className="summary">
          <p><strong>{stats.count}</strong> answers, <strong>{stats.scored}</strong> scored</p>
          {Object.entries(stats.averages).map(([k, v]) => (<p key={k}>{k.replace("_", " ")} <strong>{fmt(v)}</strong></p>))}
          {stats.avg_total_ms && <p>average time <strong>{stats.avg_total_ms} ms</strong></p>}
        </div>
      )}
      {rows.length === 0 && <p className="empty big">No answers yet.</p>}
      <div className="tablewrap">
        <table>
          <thead><tr><th>Question</th><th>Faith.</th><th>Relev.</th><th>Prec.</th><th>Cite</th><th>Time</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td>{r.question}</td>
                <td>{fmt(r.scores?.faithfulness?.score)}</td>
                <td>{fmt(r.scores?.relevance?.score)}</td>
                <td>{fmt(r.scores?.context_precision?.score)}</td>
                <td>{fmt(r.scores?.citation_accuracy?.score)}</td>
                <td>{r.timings?.total_ms ? Math.round(r.timings.total_ms) + " ms" : "n/a"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
