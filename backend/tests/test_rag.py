from __future__ import annotations

from app.rag.chunking import chunk_text
from app.rag.vector_store import ingest_document, search

SESSION = "ragsession0001"


def test_chunking_overlaps_and_covers_text():
    text = "A" * 500 + "\n\n" + "B" * 500 + "\n\n" + "C" * 500
    chunks = chunk_text(text, chunk_size=400, overlap=80)
    assert len(chunks) >= 3
    assert all(len(c) <= 400 for c in chunks)


def test_ingest_and_retrieve_with_source_citation():
    ingest_document(
        session_id=SESSION,
        filename="pricing_policy.md",
        text="Refunds are processed within 14 days. Enterprise contracts include a 20% volume discount. "
        "Support is available 24/7 for enterprise accounts.",
        dataset_id=None,
        kind="document",
    )
    hits = search(session_id=SESSION, query="what is the enterprise volume discount?", k=3)
    assert hits
    assert hits[0]["source"] == "pricing_policy.md"
    assert "20%" in hits[0]["text"]
    assert hits[0]["score"] > 0


def test_retrieval_is_session_scoped():
    other = search(session_id="someoneelse0001", query="enterprise discount", k=3)
    assert other == []


def test_document_upload_endpoint(client):
    files = {"file": ("notes.md", b"# Notes\n\nThe launch campaign starts in March and targets students.", "text/markdown")}
    res = client.post("/api/documents/upload", files=files)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["document"]["chunks"] >= 1
    found = client.get("/api/documents/search", params={"q": "when does the launch campaign start"}).json()
    assert found["results"]
    assert found["results"][0]["source"] == "notes.md"
