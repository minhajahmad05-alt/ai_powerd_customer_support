from app.core.memory import get_memory


def _uid(customer_id: int) -> str:
    """Mem0 isolation key: one id per customer, no whitespace."""
    return f"customer-{customer_id}"


def remember(customer_id: int, text: str, infer: bool = True) -> list[dict]:
    """Store memory for one customer.

    infer=True lets the LLM extract short facts and skip duplicates.
    infer=False stores the text exactly as given (useful for seeding tests).
    """
    result = get_memory().add(text, user_id=_uid(customer_id), infer=infer)
    items = result.get("results", []) if isinstance(result, dict) else result
    return [
        {
            "id": item.get("id"),
            "memory": item.get("memory") or item.get("data") or "",
            "event": item.get("event", ""),
        }
        for item in items
    ]


def recall(customer_id: int, query: str, k: int = 5) -> list[dict]:
    """Return this customer's memories relevant to the query (higher score = closer)."""
    result = get_memory().search(
        query,
        filters={"user_id": _uid(customer_id)},
        top_k=k,
    )
    items = result.get("results", []) if isinstance(result, dict) else result
    return [
        {
            "id": item.get("id"),
            "memory": item.get("memory", ""),
            "score": item.get("score"),
        }
        for item in items
    ]