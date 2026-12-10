import logging
from functools import lru_cache

from langchain_openai import OpenAIEmbeddings
from langchain_qdrant import QdrantVectorStore, RetrievalMode
from qdrant_client import QdrantClient, models

from app.core.config import settings

logger = logging.getLogger(__name__)

# LangChain stores your metadata under the "metadata." payload prefix
KB_PAYLOAD_INDEXES = {
    "metadata.document_id": models.PayloadSchemaType.KEYWORD,
    "metadata.source": models.PayloadSchemaType.KEYWORD,
    "metadata.category": models.PayloadSchemaType.KEYWORD,
}


@lru_cache
def get_client() -> QdrantClient:
    if not settings.qdrant_url:
        raise RuntimeError("QDRANT_URL is not set")
    return QdrantClient(
    url=settings.qdrant_url,
    api_key=settings.qdrant_api_key or None,
    check_compatibility=False,  # client 1.15.x (langchain-qdrant cap) vs server 1.20.x
)


@lru_cache
def get_embeddings() -> OpenAIEmbeddings:
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is not set")
    return OpenAIEmbeddings(
        model=settings.openai_embedding_model,
        dimensions=settings.openai_embedding_dimension,
        api_key=settings.openai_api_key,
    )


def ensure_kb_collection() -> None:
    """Create the KB collection and filter indexes if missing (idempotent)."""
    client = get_client()
    name = settings.qdrant_kb_collection

    if not client.collection_exists(name):
        client.create_collection(
            collection_name=name,
            vectors_config=models.VectorParams(
                size=settings.openai_embedding_dimension,
                distance=models.Distance.COSINE,
            ),
        )
        logger.info("qdrant_collection_created: %s", name)

    info = client.get_collection(name)

    # Guard against a model/dimension change after the collection was created
    size = getattr(info.config.params.vectors, "size", None)
    if size is not None and size != settings.openai_embedding_dimension:
        raise RuntimeError(
            f"Collection '{name}' has dimension {size}, but settings say "
            f"{settings.openai_embedding_dimension}. Delete and re-ingest."
        )

    existing = set((info.payload_schema or {}).keys())
    for field_name, field_schema in KB_PAYLOAD_INDEXES.items():
        if field_name not in existing:
            client.create_payload_index(
                collection_name=name,
                field_name=field_name,
                field_schema=field_schema,
                wait=True,
            )


@lru_cache
def get_kb_vector_store() -> QdrantVectorStore:
    ensure_kb_collection()
    return QdrantVectorStore(
        client=get_client(),
        collection_name=settings.qdrant_kb_collection,
        embedding=get_embeddings(),
        retrieval_mode=RetrievalMode.DENSE,
    )