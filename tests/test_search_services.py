import pytest
from langchain_core.documents import Document
from qdrant_client import models

from app.services import kb_service, memory_service


# ---------------------------------------------------------------- knowledge base search
class FakeStore:
    def __init__(self):
        self.results = []
        self.calls = []

    def similarity_search_with_score(self, query, k, filter=None):
        self.calls.append({"query": query, "k": k, "filter": filter})
        return self.results


def _hit(source, score, category="billing"):
    doc = Document(
        page_content=f"text from {source}",
        metadata={"source": source, "title": source.title(), "category": category, "section": ""},
    )
    return doc, score


@pytest.fixture()
def store(monkeypatch):
    fake = FakeStore()
    monkeypatch.setattr("app.services.kb_service.get_kb_vector_store", lambda: fake)
    return fake


def test_one_article_cannot_fill_the_whole_list(store):
    store.results = [_hit("a.md", 0.9), _hit("a.md", 0.8), _hit("a.md", 0.7), _hit("b.md", 0.6)]

    hits = kb_service.search_kb("q", k=4, per_source=2)

    assert [h["source"] for h in hits] == ["a.md", "a.md", "b.md"]


def test_weak_matches_are_dropped_by_min_score(store):
    store.results = [_hit("a.md", 0.6), _hit("b.md", 0.2)]

    hits = kb_service.search_kb("q", min_score=0.25)

    assert [h["source"] for h in hits] == ["a.md"]


def test_k_limits_the_number_of_hits(store):
    store.results = [_hit(f"{i}.md", 0.9 - i / 100) for i in range(10)]

    assert len(kb_service.search_kb("q", k=3)) == 3


def test_search_over_fetches_before_capping(store):
    kb_service.search_kb("q", k=4)

    assert store.calls[0]["k"] == 12


def test_category_becomes_a_metadata_filter(store):
    kb_service.search_kb("q", category="billing")

    condition = store.calls[0]["filter"].must[0]
    assert isinstance(store.calls[0]["filter"], models.Filter)
    assert condition.key == "metadata.category"
    assert condition.match.value == "billing"


def test_no_category_means_no_filter(store):
    kb_service.search_kb("q")

    assert store.calls[0]["filter"] is None


def test_hits_are_plain_dicts_with_rounded_scores(store):
    store.results = [_hit("a.md", 0.123456)]

    [hit] = kb_service.search_kb("q")

    assert set(hit) == {"text", "source", "title", "category", "section", "score"}
    assert hit["score"] == 0.1235


# ---------------------------------------------------------------- customer memory
class FakeMemory:
    def __init__(self):
        self.added, self.searches = [], []
        self.add_result = None

    def add(self, text, user_id, infer=True):
        self.added.append((text, user_id, infer))
        if self.add_result is not None:
            return self.add_result
        return {"results": [{"id": "abc", "memory": text, "event": "ADD"}]}

    def search(self, query, filters=None, top_k=20):
        self.searches.append((query, filters, top_k))
        return {"results": [{"id": "abc", "memory": "Prefers email.", "score": 0.9}]}


@pytest.fixture()
def mem(monkeypatch):
    fake = FakeMemory()
    monkeypatch.setattr("app.services.memory_service.get_memory", lambda: fake)
    return fake


def test_remember_is_scoped_to_one_customer(mem):
    result = memory_service.remember(7, "Prefers email.", infer=False)

    assert mem.added == [("Prefers email.", "customer-7", False)]
    assert result == [{"id": "abc", "memory": "Prefers email.", "event": "ADD"}]


def test_recall_is_scoped_to_one_customer(mem):
    result = memory_service.recall(7, "contact preference", k=3)

    assert mem.searches == [("contact preference", {"user_id": "customer-7"}, 3)]
    assert result == [{"id": "abc", "memory": "Prefers email.", "score": 0.9}]


def test_different_customers_never_share_a_scope(mem):
    memory_service.recall(1, "q")
    memory_service.recall(2, "q")

    assert mem.searches[0][1] != mem.searches[1][1]


def test_older_result_shapes_are_understood(mem):
    mem.add_result = [{"id": "1", "data": "Old style", "event": "UPDATE"}]

    assert memory_service.remember(1, "x") == [{"id": "1", "memory": "Old style", "event": "UPDATE"}]
