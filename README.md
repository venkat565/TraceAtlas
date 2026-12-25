# TraceAtlas

Search PDFs, Markdown and text documents on your own computer. TraceAtlas combines keyword and vector search, shows the passages behind each answer and can summarize a r?sum? using sentences from the source.

![TraceAtlas workspace preview](docs/workspace.png)

## Start on Windows

Install Python 3.12 and double-click **Start-Windows.cmd**. Choose option 1 for local search without a model download. Open [TraceAtlas](http://127.0.0.1:5050) and keep the terminal running. If port 5050 is busy, after the initial setup run **Start-PDF.cmd** and open [port 5051](http://127.0.0.1:5051). Both launchers support PDFs.

- Select **Add document** to import a file under 6 MB, or **Load sample runbooks** to explore the included examples.
- Ask ?How long are database backups retained?? after loading the samples. Expand **Evidence** to see the source.
- For a r?sum?, try ?Summarize my resume in 100 words.? Include the full filename to choose a specific version. The summary selects whole sentences up to the requested word count, capped at 500 words.
- Use **Follow-up search** to include the last question. The browser retains up to 15 recent questions, answers and source names. Clear history separately from removing documents.

Extracted text stays in the local SQLite database. The database, environment files and virtual environment are excluded from Git.

The launcher defaults to local excerpts. Select option 2 for Ollama after downloading the model below. On 8 GB start with just the small chat model, close other memory-heavy applications and keep character vectors. Performance depends on available RAM and CPU. For optional dense retrieval run "ollama pull nomic-embed-text" and set EMBED_MODEL to nomic-embed-text before launching manually. Model files are separate downloads.

PDF limits are 80 pages and 250,000 extracted characters per document. Use trusted unlocked text PDFs. Scans require OCR. Complex tables and columns may extract out of order. Short lines may gain punctuation during heading cleanup. Page numbers start at 1 and count blank pages.

## Optional hosted generation

Disabled by default. This path requires a separately billed API key. Only if you want questions and matching excerpts sent to OpenAI, set OPENAI_API_KEY in the process environment and CHAT_MODEL to openai/gpt-4o-mini. Start manually with python app.py in the activated environment. Never commit keys. The Windows launcher resets model settings for local use.

## Run locally

Use Python 3.12 or newer. From the extracted TraceAtlas directory on Windows run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

On macOS or Linux run

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5050 and click **Load sample runbooks**. The four included policies are fictional. Try these three checks.

1. Ask **When is rollback mandatory?** Look for an error rate above 2 percent for three consecutive minutes. Expand evidence [1] to inspect the original paragraph.
2. Ask **What is the travel budget?** The default setup should abstain.
3. Add a searchable PDF, UTF-8 Markdown or text file under 6 MB. Ask about a unique phrase, restart the app to check persistence, then remove the file.

The default mode selects source sentences locally. It requires no model download or API key. For full generative RAG, enable the following integration.

## Local generative RAG

Install and start [Ollama](https://ollama.com/). Stop the Flask process. In PowerShell run

```powershell
ollama pull qwen2.5:1.5b
$env:CHAT_MODEL="qwen2.5:1.5b"
.\.venv\Scripts\python.exe app.py
```

For an activated Unix environment use `CHAT_MODEL=qwen2.5:1.5b python app.py` after pulling the models. The header shows the active configuration. Check that answers say **generated** and inspect the cited passages. Set either variable independently to isolate the effect of retrieval or generation.

The server calls /api/embed and /api/chat on OLLAMA_HOST (default http://127.0.0.1:11434). Use a trusted endpoint because embeddings send document text and chat sends retrieved passages. If embedding fails, retrieval falls back to local TF-IDF. Restart to retry. A failed chat request falls back to excerpts. Citation validation checks reference numbers and format only. Read the passages to verify the claims.

## How it works

```mermaid
flowchart LR
  A[PDF or Markdown or TXT] --> B[(SQLite)]
  B --> C[Heading-aware chunks]
  C --> D[BM25]
  C --> E[Character TF-IDF or Ollama embeddings]
  Q[Question] --> D
  Q --> E
  D --> F[Reciprocal rank fusion]
  E --> F
  F --> G[Coverage and cosine reranking]
  G --> H{Evidence?}
  H -->|No| I[Abstain]
  H -->|Yes| J[Extract sentences or call Ollama]
  J --> K[Answer and numbered passages]
```

- **Indexing** splits sections into 180-word windows with 35 words of overlap. The heading participates in retrieval. SQLite stores originals, and each write rebuilds an in-memory snapshot. A failed build rolls back the write.
- **Retrieval** uses BM25 with k1 = 1.5 and b = 0.75. Character n-grams of lengths 3–5 provide typo tolerance. Ollama replaces that branch with normalized dense vectors.
- **Ranking** takes up to 30 candidates per branch. Each contributes 1/(60 + rank). The final score combines 30 times the fused score, 0.35 times query term coverage and 0.25 times cosine similarity. The top four surviving passages feed the answer stage. These are heuristic weights. Scores are not probabilities.
- **Generation** requests JSON claims with passage IDs. The server checks each ID against the retrieved set and renders the references. Empty claims trigger abstention.

## Evaluation

Run these in the virtual environment. On Windows you can replace python with .\.venv\Scripts\python.exe.

```bash
python -m unittest -v
python evaluate.py
```

Local results on 12 labeled questions and 3 out-of-scope questions using the eight sample passages, without Ollama

| Method | Hit@1 | Hit@3 | MRR@3 | Unknown rejected |
|---|---:|---:|---:|---:|
| BM25 | 0.75 | 0.75 | 0.75 | 3/3 |
| Character TF-IDF | 0.92 | 1.00 | 0.96 | 2/3 |
| Hybrid | 0.83 | 0.83 | 0.83 | 3/3 |

Hit@k counts questions whose target section appeared within k results. MRR@3 averages reciprocal rank, with zero for misses. Each pipeline uses its own acceptance gate, so the table measures ranking and filtering together. Character matching retrieved more relevant passages but answered one unrelated query. Hybrid rejected all three unrelated queries and missed two relevant ones. Weak lexical overlap can suppress a good paraphrase.

This small development set measures retrieval only. It cannot establish production accuracy or factuality. For a stronger experiment, label unseen documents, reserve a held-out set, tune thresholds on separate validation questions and measure citation support manually. Tests mock Ollama calls.

## HTTP API

Use the X-Atlas header with value 1 for all mutations and queries. The UI adds it automatically.

| Method | Path | Input |
|---|---|---|
| GET | /api/library | None |
| POST | /api/sample | None, skips existing names |
| POST | /api/files | Multipart field file |
| DELETE | /api/files/name.md | Stored filename |
| POST | /api/ask | JSON question, up to 600 characters |

```bash
curl -X POST -H 'X-Atlas: 1' http://127.0.0.1:5050/api/sample
curl -H 'X-Atlas: 1' -H 'Content-Type: application/json' -d '{"question":"Who approves emergency access?"}' http://127.0.0.1:5050/api/ask
```

## Docker

```bash
docker build -t traceatlas .
docker run --rm -p 127.0.0.1:5050:5050 -v atlas-data:/data traceatlas
```

## Scope and tradeoffs

Designed for one trusted user and one server process. No login, tenant isolation or encryption at rest. Keep it on localhost. Uploaded text may contain prompt injection. The model has no tools, but its output can still be misleading. Review sources before acting. The English stopword list and filename sanitization limit multilingual support. Full index rebuilds keep the implementation inspectable but become expensive as the library grows. For larger corpora, persist embeddings by content hash and move indexing into a background worker.

## Repository guide

- **engine.py** contains splitting, search, model calls and SQLite transactions.
- **app.py** exposes the Flask API and serves the UI in **web/**.
- **sample/** contains the runbooks. **evaluate.py** holds the relevance labels.
- **test_app.py** covers the API, chunk overlap, abstention, model adapters, invalid citations and model outages.
- **.github/workflows/check.yml** runs tests and writes evaluation results to the workflow summary.
