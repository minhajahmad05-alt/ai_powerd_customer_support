import os
import warnings
from functools import lru_cache
from functools import lru_cache
os.environ.setdefault("MEM0_TELEMETRY", "False")

from mem0 import Memory

from app.core.config import settings

warnings.filterwarnings(
    "ignore",
    message="Qdrant client version .* is incompatible with server version",
)

@lru_cache
def get_memory() -> Memory:
    config = {
        "vector_store": {
            "provider": "qdrant",
            "config": {
                "collection_name": settings.qdrant_memory_collection,
                "url": settings.qdrant_url,
                "api_key": settings.qdrant_api_key or None,
                "embedding_model_dims": settings.openai_embedding_dimension,
            },
        },
        "embedder": {
            "provider": "openai",
            "config": {
                "model": settings.openai_embedding_model,
                "embedding_dims": settings.openai_embedding_dimension,
                "api_key": settings.openai_api_key,
            },
        },
        "llm": {
            "provider": "openai",
            "config": {
                "model": settings.memory_llm_model,
                "temperature": 0.1,
                "api_key": settings.openai_api_key,
            },
        },
    }
    return Memory.from_config(config)