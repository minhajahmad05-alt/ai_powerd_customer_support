from app.services.kb_service import search_kb

CASES = [
    ("I was charged twice this month", "duplicate-charges.md"),
    ("how do I get my money back", "refund-policy.md"),
    ("my payment failed but card is fine", "failed-payments.md"),
    ("data not syncing between devices", "sync-troubleshooting.md"),
    ("API returning 500 errors", "api-errors-and-outages.md"),
]
OFF_TOPIC = "what is the weather in Paris"


def main() -> None:
    passed = 0
    for query, expected in CASES:
        hits = search_kb(query, k=4)
        top = hits[0] if hits else None
        ok = top is not None and top["source"] == expected
        in_top3 = expected in [h["source"] for h in hits[:3]]
        passed += ok
        print(
            f"{'PASS' if ok else 'FAIL'}  {query!r}\n"
            f"      top={top['source'] if top else None} "
            f"({top['score'] if top else '-'})  expected={expected}  in_top3={in_top3}"
        )
    off = search_kb(OFF_TOPIC, k=1)
    print(f"\nOff-topic top score: {off[0]['score'] if off else None}")
    print(f"{passed}/{len(CASES)} passed")


if __name__ == "__main__":
    main()