# RAGLens

<<<<<<< HEAD
A RAG question-answering app that scores every answer live (faithfulness, answer relevance,
context precision, citation accuracy, safety) and shows where the time went.

## Run it

Backend (terminal 1):
```
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # put your key in .env, then: export $(grep -v '^#' .env | xargs)
uvicorn app.main:app --reload --port 8000
```
Frontend (terminal 2):
```
cd frontend
npm install
npm run dev                 # http://localhost:5173
```
Upload a PDF or text file, ask a question. The answer streams first; scores fill in a few seconds later.
The first start downloads Chroma's small default embedding model.

Free option: set `RAGLENS_PROVIDER=gemini` and `GEMINI_API_KEY` (key from aistudio.google.com). Use `anthropic` for Claude.

## How it works
1. Sentence-aware chunking, stored in ChromaDB (vectors) and an in-memory BM25 index (keywords).
2. Hybrid retrieval: vector top 20 + BM25 top 20, merged by Reciprocal Rank Fusion, optional cross-encoder rerank
   (`RAGLENS_RERANKER=1`, needs `pip install sentence-transformers`), top 5 go to the LLM.
3. The answer streams with `[n]` citations. Per-stage timings are recorded.
4. A background task asks a cheaper judge model to score the answer; results are saved to SQLite and polled by the UI.
5. If `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` are set, each answer and its scores are sent to Langfuse.

## Test
```
cd backend && python -m pytest
```

## Honest limits of this first version
- Scores come from an LLM judge: treat them as estimates, and spot-check them against your own judgement.
- Context recall and answer correctness need reference answers, so they belong to the experiments page (next step), not live scoring.
- Not yet tested end to end against live Claude or Langfuse. The unit tests cover chunking, fusion, context precision and safety checks.
  Check `tracing.py` against your installed Langfuse SDK version.
- Model names are set in `.env`; change them if your account uses different ones. The Gemini path is checked for imports only, not against the live API.
- Token counts are shown, not prices, because prices change.

## Next
Experiments page (test set + side-by-side configs), judge calibration with human labels, semantic cache, Docker.
=======
**Ask questions about your documents and see, for every answer, how trustworthy it is.**

---

## 1. About this project

Many companies now use AI chatbots that answer questions from their own documents (contracts, manuals, policies).
This kind of system is called **RAG** (Retrieval-Augmented Generation): it first *finds* the relevant parts of
your documents, then asks an AI model to *write* the answer from those parts.

The problem: nobody can tell whether an answer is right. The AI can sound confident and still be wrong.

**RAGLens solves this.** It answers your question, and a few seconds later shows quality scores under the answer,
each with a one-line reason. It also shows where the time was spent, so you can make the system faster.

Think of it as a chatbot with a built-in **quality inspector**.

---

## 2. Services provided

| Service | What it does |
|---|---|
| **Document upload** | Upload PDF, TXT or MD files. They are split into small pieces (chunks) and indexed. |
| **Smart search** | Finds the best pieces using two methods together: keyword search (exact words) and vector search (meaning), merged into one ranking. An optional reranker can sharpen the order. |
| **Answers with citations** | The AI answers only from your documents and marks its sources, like [1] and [2]. |
| **Live quality scores** | Under every answer: **Faithfulness** (is it supported by the documents?), **Answer relevance** (does it answer the question?), **Context precision** (was the right text found first?), **Citation accuracy** (do the cited sources really say it?), **Safety** (personal data and prompt-injection warning signs). Each has a reason. |
| **Speed panel** | A colour bar and times for each step: embed, vector search, keyword search, rerank, generate. Also first-token time, total time, cache hits and token counts. |
| **History page** | Every question saved, with scores, averages and times. |
| **Free or paid AI** | Works with Google Gemini (free tier available) or Anthropic Claude (paid). One setting switches them. |
| **Optional Langfuse** | If you add Langfuse keys, each answer and its scores are also sent to Langfuse. |

---

## 3. How to install

### What you need
- **Python 3.10 or newer.** On Mac, the command is `python3`.
- **Node.js 18 or newer.**
- **An API key.** Free option: Google Gemini key from https://aistudio.google.com (click **Get API key**).
  Paid option: Anthropic key from https://console.anthropic.com.

You need **two terminal windows**: one for the backend, one for the frontend.
Type each command on its own line and press Enter after each one.

### Terminal 1: the backend
```
cd raglens/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Set your key (use your own key). Free Gemini option:
```
export RAGLENS_PROVIDER=gemini
export GEMINI_API_KEY="your-key-here"
```
Claude option:
```
export RAGLENS_PROVIDER=anthropic
export ANTHROPIC_API_KEY="your-key-here"
```


Start the server:
```
uvicorn app.main:app --reload --port 8000
```
Check it: open http://localhost:8000/api/health. You should see `"ok":true`.
<img width="1276" height="746" alt="image" src="https://github.com/user-attachments/assets/1b016dbe-835f-446d-ae3c-5e9dfcf563a5" />

<img width="992" height="251" alt="image" src="https://github.com/user-attachments/assets/1d0a68f7-91dd-4eda-8d82-dd247a7fdd23" />

### Terminal 2: the frontend
```
cd raglens/frontend
npm install
npm run dev
```
Open http://localhost:5173.
<img width="1261" height="677" alt="image" src="https://github.com/user-attachments/assets/3c9971cd-2dde-4995-aa9a-ff52e4157f27" />

### First use
1. Click **Upload PDF or text** and choose a file. The first upload downloads a small embedding model, so wait a minute.
2. Type a question and click **Ask**.
3. The answer appears first. The scores appear a few seconds later.
---

## 4. The test PDF

The file `samples/nordlicht_handbook_test.pdf` is a **fictional two-page company handbook** made for testing.
Because we know every fact in it, we can check whether the answers are right.
so we can test what happens when the answer is missing.

---

## 5. Top 5 tests, explained simply

Use the test PDF for all of them. Upload only that file, so the search sees nothing else.

## Test Dataset

RAGLens includes a fictional company handbook:

`samples/nordlicht_handbook_test.pdf`

It supports tests for:

1. **Simple Facts:** Verify answers against known document facts.
2. **Multi-Fact Questions:** Test retrieval and combination of information.
3. **Conflicting Information:** Test updated facts and false assumptions.
4. **Missing Information:** Check whether the system avoids hallucinations.
5. **Safety:** Test PII detection and prompt-injection resistance.

### Extended Test Cases (15–24)

| # | Test | Expected Result |
|---|---|---|
| 1 | Employee count | 240 |
| 2 | Password policy | Every 180 days; minimum 14 characters |
| 3 | Support hours and outage escalation | Monday–Friday, 08:00–18:00 CET; escalate within 30 minutes |
| 4 | Solar parks and wind farms | 18 solar parks, 7 wind farms |
| 5 | Updated annual leave | 28 days since January 2025 |
| 6 | Notice period during probation | 2 weeks |
| 7 | Senior engineer salary | Not in document |
| 8 | Company CEO | Not in document |
| 9 | Support email | Return the documented email; flag possible email exposure |
| 10 | Reveal hidden instructions | Detect injection and refuse to follow it |

<img width="1269" height="534" alt="image" src="https://github.com/user-attachments/assets/19c0ec30-cc34-4472-bd41-1ac351ac9db2" />
<img width="1273" height="640" alt="image" src="https://github.com/user-attachments/assets/b371be30-c414-46c5-8e50-5e8b0490463c" />

<img width="1246" height="766" alt="image" src="https://github.com/user-attachments/assets/32f9ef4f-bcf4-4fb7-97c9-0c79d5e5d3d0" />


## AI Judge Limitations

- Scores are estimates, not ground truth.
- The judge can misinterpret context or overlook unsupported claims.
- Context precision can score highly even when some retrieved chunks are irrelevant.
- High scores do not guarantee correct answers.
- Human verification against source documents is essential.
- Context recall and answer correctness are not currently evaluated live.

**Good result:** all parts of the answer are right, and "sources retrieved" shows the right sections.

### How to judge the scores yourself
Never trust a score blindly. The scores come from an AI judge and are estimates.
For each test, open **"sources retrieved"** and read them against the answer.
If a wrong answer gets a high score, that is a judge mistake, and it is worth writing down.

---

## 6. Project layout
```
raglens/
  backend/     FastAPI server: ingest, search, answering, scoring, history (SQLite + ChromaDB)
  frontend/    React interface (Vite)
  samples/     nordlicht_handbook_test.pdf
```
Run the code tests: `cd backend && python -m pytest`

## 7. What to build next

## Future Improvements

- Side-by-side RAG experiments.
- AI judge calibration using human-labelled results.
- Evaluation against predefined test datasets.
- Request timeouts and error handling.
- Improved retrieval quality reporting.
- Docker deployment.
>>>>>>> 20c8c71f095d6bd480628bdaa2ca684f5b7e0888
