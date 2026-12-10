from __future__ import annotations

import logging
import re
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from langchain_core.documents import Document
from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)
from qdrant_client import models

from app.core.config import settings
from app.core.qdrant import get_client, get_kb_vector_store

logger = logging.getLogger(__name__)

CHUNK_SIZE = 1500
CHUNK_OVERLAP = 120
BATCH_SIZE = 64
ALLOWED_CATEGORIES = {"billing", "technical", "account", "shipping", "general"}

# Split on headings first, then by size, so chunks follow the article structure
header_splitter = MarkdownHeaderTextSplitter(
    headers_to_split_on=[("#", "h1"), ("##", "h2")],
    strip_headers=False,
)
size_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
)


def parse_article(path: Path) -> tuple[dict[str, str], str]:
    """Return (front-matter dict, markdown body)."""
    raw = path.read_text(encoding="utf-8-sig")
    if not raw.startswith("---"):
        raise ValueError(f"{path.name}: missing front matter")

    _, header, body = raw.split("---", 2)
    meta: dict[str, str] = {}
    for line in header.strip().splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip().lower()] = value.strip()

    if not meta.get("title"):
        raise ValueError(f"{path.name}: front matter needs a title")
    if meta.get("category") not in ALLOWED_CATEGORIES:
        raise ValueError(
            f"{path.name}: category must be one of {sorted(ALLOWED_CATEGORIES)}"
        )
    return meta, body.strip()


def build_chunks(path: Path) -> tuple[str, list[Document], list[str]]:
    """Return (document_id, chunk documents, deterministic point ids).

    Short articles stay whole, so one hit holds the cause and the fix together.
    Long articles are split by heading first, then by size.
    """
    meta, body = parse_article(path)
    document_id = str(uuid5(NAMESPACE_URL, f"support-kb-document:{path.name}"))

    # Drop the leading "# Title" line (the title is prefixed separately below)
    # and trailing spaces left by markdown line breaks
    body = re.sub(r"^#\s.*\n", "", body, count=1).strip()
    body = re.sub(r"[ \t]+\n", "\n", body)

    if len(body) <= CHUNK_SIZE:
        chunks = [Document(page_content=body, metadata={})]
    else:
        sections = header_splitter.split_text(body)
        chunks = size_splitter.split_documents(sections)

    docs: list[Document] = []
    ids: list[str] = []
    for index, chunk in enumerate(chunks):
        text = chunk.page_content.strip()
        if not text:
            continue

        point_id = str(
            uuid5(NAMESPACE_URL, f"support-kb-point:{path.name}|{index}")
        )
        metadata = {
            "document_id": document_id,
            "source": path.name,
            "title": meta["title"],
            "category": meta["category"],
            "section": chunk.metadata.get("h2", ""),
            "chunk_index": index,
            "chunk_id": point_id,
        }
        # Prefix the title so a chunk like "Takes 5-7 days" is never ambiguous
        docs.append(
            Document(page_content=f"{meta['title']}\n\n{text}", metadata=metadata)
        )
        ids.append(point_id)

    return document_id, docs, ids


def delete_document(document_id: str) -> None:
    """Remove old chunks of one article, so edits never leave stale chunks."""
    get_client().delete(
        collection_name=settings.qdrant_kb_collection,
        points_selector=models.FilterSelector(
            filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="metadata.document_id",
                        match=models.MatchValue(value=document_id),
                    )
                ]
            )
        ),
        wait=True,
    )


def ingest_kb(kb_dir: Path | None = None) -> dict[str, int]:
    kb_dir = Path(kb_dir or settings.kb_dir)
    files = sorted(kb_dir.glob("*.md"))
    if not files:
        raise FileNotFoundError(f"No .md files found in {kb_dir}")

    store = get_kb_vector_store()  # also ensures collection and indexes exist
    total_chunks = 0

    for path in files:
        document_id, docs, ids = build_chunks(path)
        delete_document(document_id)
        for start in range(0, len(docs), BATCH_SIZE):
            store.add_documents(
                documents=docs[start : start + BATCH_SIZE],
                ids=ids[start : start + BATCH_SIZE],
            )
        total_chunks += len(docs)
        print(f"{path.name:<32} {len(docs)} chunks")

    points = get_client().count(settings.qdrant_kb_collection, exact=True).count
    return {"files": len(files), "chunks": total_chunks, "points_in_collection": points}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("Ingestion complete:", ingest_kb())