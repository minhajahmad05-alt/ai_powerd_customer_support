def _customer(client, email="a@example.com"):
    r = client.post("/customers", json={"name": "A", "email": email})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _ticket(client, customer_id, **extra):
    body = {"customer_id": customer_id, "subject": "Subject", "body": "Body", **extra}
    r = client.post("/tickets", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_duplicate_email_returns_409(client):
    _customer(client)
    r = client.post("/customers", json={"name": "B", "email": "a@example.com"})
    assert r.status_code == 409


def test_missing_customer_returns_404(client):
    assert client.get("/customers/9999").status_code == 404


def test_create_and_get_ticket(client):
    cid = _customer(client)
    created = _ticket(client, cid, priority="high", category="billing")

    fetched = client.get(f"/tickets/{created['id']}")

    assert fetched.status_code == 200
    assert fetched.json()["status"] == "open"
    assert fetched.json()["priority"] == "high"


def test_ticket_for_missing_customer_returns_404(client):
    r = client.post("/tickets", json={"customer_id": 9999, "subject": "x", "body": "y"})
    assert r.status_code == 404


def test_invalid_priority_is_rejected_on_create_and_on_filter(client):
    cid = _customer(client)
    bad = client.post(
        "/tickets", json={"customer_id": cid, "subject": "x", "body": "y", "priority": "urgent"}
    )

    assert bad.status_code == 422
    assert client.get("/tickets", params={"priority": "urgent"}).status_code == 422


def test_filter_by_status_and_customer(client):
    a, b = _customer(client, "a@example.com"), _customer(client, "b@example.com")
    first = _ticket(client, a)
    _ticket(client, a)
    _ticket(client, b)
    client.patch(f"/tickets/{first['id']}", json={"status": "resolved"})

    resolved = client.get("/tickets", params={"status": "resolved"}).json()
    mine = client.get("/tickets", params={"customer_id": a}).json()

    assert [t["id"] for t in resolved] == [first["id"]]
    assert len(mine) == 2


def test_list_is_newest_first(client):
    cid = _customer(client)
    first = _ticket(client, cid)
    second = _ticket(client, cid)

    ids = [t["id"] for t in client.get("/tickets").json()]

    assert ids == [second["id"], first["id"]]


def test_patch_changes_only_the_given_fields(client):
    cid = _customer(client)
    created = _ticket(client, cid, priority="high", category="billing")

    r = client.patch(f"/tickets/{created['id']}", json={"status": "pending"})

    assert r.status_code == 200
    assert r.json()["status"] == "pending"
    assert r.json()["priority"] == "high"
    assert r.json()["category"] == "billing"


def test_patch_with_null_does_not_wipe_a_field(client):
    cid = _customer(client)
    created = _ticket(client, cid)

    r = client.patch(f"/tickets/{created['id']}", json={"status": None})

    assert r.status_code == 200
    assert r.json()["status"] == "open"


def test_patch_invalid_status_and_missing_ticket(client):
    cid = _customer(client)
    created = _ticket(client, cid)

    assert client.patch(f"/tickets/{created['id']}", json={"status": "done"}).status_code == 422
    assert client.patch("/tickets/9999", json={"status": "pending"}).status_code == 404
    assert client.get("/tickets/9999").status_code == 404
