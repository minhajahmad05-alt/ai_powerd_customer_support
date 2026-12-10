from qdrant_client import models

from app.core.qdrant import get_kb_vector_store


def search_kb(
    query: str,
    k: int = 4,
    category: str | None = None,
    per_source: int = 2,
    min_score: float | None = None,
) -> list[dict]:
    """Semantic search over the KB. Higher score = more similar."""
    query_filter = None
    if category:
        query_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="metadata.category",
                    match=models.MatchValue(value=category),
                )
            ]
        )

    # Over-fetch, then cap hits per article so one article can't fill the list
    results = get_kb_vector_store().similarity_search_with_score(
        query, k=k * 3, filter=query_filter
    )

    hits: list[dict] = []
    per_source_count: dict[str, int] = {}
    for doc, score in results:
        if min_score is not None and score < min_score:
            continue
        source = doc.metadata.get("source", "")
        if per_source_count.get(source, 0) >= per_source:
            continue
        per_source_count[source] = per_source_count.get(source, 0) + 1
        hits.append(
            {
                "text": doc.page_content,
                "source": source,
                "title": doc.metadata.get("title", ""),
                "category": doc.metadata.get("category", ""),
                "section": doc.metadata.get("section", ""),
                "score": round(float(score), 4),
            }
        )
        if len(hits) == k:
            break
    return hits