import os

import pytest

from app.services.kb_service import search_kb

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(os.getenv("RUN_LIVE") != "1", reason="set RUN_LIVE=1 to run live tests"),
]

CASES = [
    ("I was charged twice this month", "duplicate-charges.md"),
    ("how do I get my money back", "refund-policy.md"),
    ("my payment failed but card is fine", "failed-payments.md"),
    ("data not syncing between devices", "sync-troubleshooting.md"),
    ("API returning 500 errors", "api-errors-and-outages.md"),
]


@pytest.mark.parametrize("query, expected", CASES)
def test_the_right_article_ranks_first(query, expected):
    hits = search_kb(query, k=4)

    assert hits and hits[0]["source"] == expected
