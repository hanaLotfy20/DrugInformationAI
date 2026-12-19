from typing import List, Optional
from fastapi import FastAPI
from pydantic import BaseModel
from api import chat

app = FastAPI()


class Msg(BaseModel):
    role: str
    content: str


class RagQuery(BaseModel):
    question: str
    language: Optional[str] = None
    conversation_context: List[Msg] = []


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/v1/rag/query")
def rag_query(q: RagQuery):
    r = chat(q.question, session_id=None)

    answer = r["answer"]
    if r["disclaimer"]:
        answer = f"{answer}\n\n{r['disclaimer']}"

    sources = [
        {
            "document_id": f"{s['drug']}-{s['section']}",
            "chunk_id": str(s["tag"]),
            "title": s["drug"],
            "source_url": s["url"],
            "excerpt": None,
            "relevance_score": None,
        }
        for s in r["sources"]
    ]

    return {
        "answer": answer,
        "language": r["language"],
        "sources": sources,
        "insufficient_evidence": False,  # هنظبطها بعد ما نعرف قيم status بالظبط
    }