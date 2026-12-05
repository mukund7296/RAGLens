export async function listDocs() {
  const r = await fetch("/api/documents");
  return r.json();
}

export async function uploadDoc(file) {
  const body = new FormData();
  body.append("file", file);
  const r = await fetch("/api/documents", { method: "POST", body });
  if (!r.ok) throw new Error((await r.json()).detail || "Upload failed");
  return r.json();
}

export async function deleteDoc(name) {
  await fetch(`/api/documents/${encodeURIComponent(name)}`, { method: "DELETE" });
}

export const getTx = (id) => fetch(`/api/transactions/${id}`).then((r) => r.json());
export const getHistory = () => fetch("/api/transactions?limit=100").then((r) => r.json());
export const getStats = () => fetch("/api/stats").then((r) => r.json());

// POST + streamed SSE. Calls onEvent(name, data) for each event.
export async function ask(question, onEvent) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 150000); // never wait more than 2.5 minutes
  const r = await fetch("/api/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
    signal: ctrl.signal,
  }).finally(() => clearTimeout(timer));
  if (!r.ok || !r.body) throw new Error("Request failed");
  const reader = r.body.getReader();
  const dec = new TextDecoder();
  let buf = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf("\n\n")) !== -1) {
      const block = buf.slice(0, i);
      buf = buf.slice(i + 2);
      const ev = /event: (.+)/.exec(block)?.[1];
      const data = /data: (.+)/.exec(block)?.[1];
      if (ev && data) onEvent(ev, JSON.parse(data));
    }
  }
}
