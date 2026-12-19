# DrugInformationAI

Arabic/English OTC drug-information RAG service. Drug-label content is based on
FDA/DailyMed sources and is for information only; it is not a substitute for
professional medical advice.

## What is included

- FastAPI RAG endpoint at `POST /api/v1/rag/query`
- Arabic and English drug-name matching, retrieval, and sourced answers
- Runtime knowledge files and precomputed embeddings under `data/`

The downloaded raw XML labels and intermediate processing files are not tracked
in Git because they exceed 800 MB. The files required to run the existing
service are included. To rebuild the knowledge base from source labels, use the
scripts under `src/data/`.

## Requirements

- Python 3.10+
- [Ollama](https://ollama.com/) running locally with the `gemma3:4b` model
- Internet access on first run to download the `BAAI/bge-m3` embedding model

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
ollama pull gemma3:4b
uvicorn serve:app --app-dir src/rag --host 127.0.0.1 --port 8000
```

Set `DRUG_MODEL` to use a different Ollama chat model. The default is
`gemma3:4b`.

## API

Health check:

```http
GET /health
```

Query:

```http
POST /api/v1/rag/query
Content-Type: application/json
```

```json
{
  "question": "ما استخدامات الباراسيتامول؟"
}
```

The response contains `answer`, `language`, `sources`, and
`insufficient_evidence`. Note: `insufficient_evidence` is currently always
`false`; the request's optional `language` and `conversation_context` fields
are accepted but are not currently used by the RAG service.

## Data and privacy

Do not commit `.env` files, credentials, or local virtual environments. Only
the runtime files needed by the RAG service are tracked under `data/`; rebuild
or download raw source data locally when needed.