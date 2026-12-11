from pathlib import Path

import pytest

from app.scripts import ingest_kb

KB_DIR = Path(__file__).resolve().parents[1] / "data" / "kb"


def write_article(tmp_path, name="refund-policy.md", title="Refund Policy", category="billing", body=None):
    if body is None:
        body = (
            f"# {title}\n\n## Eligibility\nMonthly plans can be refunded within 14 days.\n\n"
            "## Exceptions\nDuplicate charges are always refunded."
        )
    path = tmp_path / name
    path.write_text(f"---\ntitle: {title}\ncategory: {category}\n---\n\n{body}\n", encoding="utf-8")
    return path


def test_front_matter_is_parsed(tmp_path):
    meta, body = ingest_kb.parse_article(write_article(tmp_path))

    assert meta == {"title": "Refund Policy", "category": "billing"}
    assert body.startswith("# Refund Policy")


def test_horizontal_rules_in_the_body_do_not_break_parsing(tmp_path):
    path = write_article(tmp_path, body="# Refund Policy\n\nFirst part.\n\n---\n\nSecond part.")

    meta, body = ingest_kb.parse_article(path)

    assert meta["title"] == "Refund Policy"
    assert "---" in body and "Second part." in body


def test_missing_front_matter_is_rejected(tmp_path):
    path = tmp_path / "bad.md"
    path.write_text("No header here.", encoding="utf-8")

    with pytest.raises(ValueError, match="front matter"):
        ingest_kb.parse_article(path)


def test_missing_title_is_rejected(tmp_path):
    path = tmp_path / "bad.md"
    path.write_text("---\ncategory: billing\n---\n\nBody", encoding="utf-8")

    with pytest.raises(ValueError, match="title"):
        ingest_kb.parse_article(path)


def test_unknown_category_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="category"):
        ingest_kb.parse_article(write_article(tmp_path, category="billng"))


def test_short_article_stays_whole_with_the_title_prefixed(tmp_path):
    path = write_article(tmp_path)

    document_id, docs, ids = ingest_kb.build_chunks(path)

    assert len(docs) == 1 and len(ids) == 1
    text = docs[0].page_content
    assert text.startswith("Refund Policy\n\n")
    assert "# Refund Policy" not in text  # the duplicate heading line is removed
    assert "Duplicate charges are always refunded." in text
    meta = docs[0].metadata
    assert meta["source"] == "refund-policy.md"
    assert meta["category"] == "billing"
    assert meta["document_id"] == document_id
    assert meta["chunk_id"] == ids[0]


def test_ids_are_stable_across_runs_and_differ_between_files(tmp_path):
    first = ingest_kb.build_chunks(write_article(tmp_path))
    again = ingest_kb.build_chunks(write_article(tmp_path))
    other = ingest_kb.build_chunks(write_article(tmp_path, name="other.md", title="Other"))

    assert first[0] == again[0] and first[2] == again[2]  # re-ingesting overwrites, never duplicates
    assert first[0] != other[0]
    assert set(first[2]).isdisjoint(other[2])


def test_long_article_is_split_by_section(tmp_path):
    body = "# Long Article\n\n## A\n" + "alpha " * 200 + "\n\n## B\n" + "beta " * 200
    path = write_article(tmp_path, name="long.md", title="Long Article", body=body)

    _, docs, ids = ingest_kb.build_chunks(path)

    assert len(docs) == 2
    assert [d.metadata["section"] for d in docs] == ["A", "B"]
    assert [d.metadata["chunk_index"] for d in docs] == [0, 1]
    assert all(d.page_content.startswith("Long Article\n\n") for d in docs)
    assert len(set(ids)) == 2


@pytest.mark.skipif(not KB_DIR.exists(), reason="no data/kb folder")
def test_every_real_kb_article_is_valid(tmp_path):
    files = sorted(KB_DIR.glob("*.md"))
    assert files, "no KB articles found"
    titles, all_ids = [], []
    for path in files:
        meta, _ = ingest_kb.parse_article(path)
        _, docs, ids = ingest_kb.build_chunks(path)
        assert docs, f"{path.name} produced no chunks"
        titles.append(meta["title"])
        all_ids.extend(ids)

    assert len(set(titles)) == len(titles), "two articles share a title"
    assert len(set(all_ids)) == len(all_ids), "chunk ids collide"
