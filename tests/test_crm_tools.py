import json
from datetime import datetime, timedelta

from app.tools import crm_tools
from app.tools.registry import build_tools

T0 = datetime(2026, 11, 29, 12, 0)


def test_billing_history_flags_duplicate_and_failed(make_customer, make_order, make_invoice):
    c = make_customer()
    o = make_order(c)
    make_invoice(c, order=o, issued_at=T0)
    make_invoice(c, order=o, issued_at=T0 + timedelta(minutes=4))
    failed = make_invoice(c, order=make_order(c), status="failed", issued_at=T0 + timedelta(days=1))

    result = crm_tools.get_billing_history(c.id)

    assert result["invoice_count"] == 3
    assert len(result["duplicate_charges"]) == 1
    assert result["failed_invoice_ids"] == [failed.id]
    assert all(isinstance(i["amount"], str) for i in result["invoices"])
    json.dumps(result)  # must be JSON-safe (no Decimal or datetime objects)


def test_billing_history_for_clean_customer_has_no_flags(make_customer, make_order, make_invoice):
    c = make_customer()
    make_invoice(c, order=make_order(c))

    result = crm_tools.get_billing_history(c.id)

    assert result["duplicate_charges"] == []
    assert result["failed_invoice_ids"] == []


def test_customer_profile_counts_tickets(make_customer, make_ticket):
    c = make_customer(name="Dana", plan="pro")
    make_ticket(c)
    make_ticket(c, status="resolved")

    result = crm_tools.get_customer_profile(c.id)

    assert result["name"] == "Dana"
    assert result["plan"] == "pro"
    assert result["ticket_count"] == 2


def test_customer_profile_unknown_customer():
    assert crm_tools.get_customer_profile(9999) == {"error": "Customer not found"}


def test_order_status_returns_own_order(make_customer, make_order):
    c = make_customer()
    o = make_order(c)

    result = crm_tools.get_order_status(c.id, o.id)

    assert result["order_id"] == o.id
    assert result["status"] == "active"


def test_order_status_hides_other_customers_orders(make_customer, make_order):
    a, b = make_customer(), make_customer()
    other = make_order(b)

    stolen = crm_tools.get_order_status(a.id, other.id)
    missing = crm_tools.get_order_status(a.id, 9999)

    assert "error" in stolen
    assert stolen == missing  # the same answer, so nothing leaks about who owns what


def test_open_tickets_lists_open_and_pending_newest_first(make_customer, make_ticket):
    c = make_customer()
    older = make_ticket(c, status="pending", created_at=datetime(2026, 11, 20, 9, 0))
    newer = make_ticket(c, status="open", created_at=datetime(2026, 12, 1, 9, 0))
    make_ticket(c, status="resolved", created_at=datetime(2026, 12, 2, 9, 0))

    result = crm_tools.get_open_tickets(c.id)

    assert result["count"] == 2
    assert [t["id"] for t in result["tickets"]] == [newer.id, older.id]
    assert all(isinstance(t["age_days"], int) and t["age_days"] >= 0 for t in result["tickets"])
    json.dumps(result)


# ---------------------------------------------------------------- registry
def test_tools_never_expose_customer_id(make_customer):
    c = make_customer()
    tools = build_tools(c.id)

    assert {t.name for t in tools} == {
        "get_customer_profile",
        "get_billing_history",
        "get_order_status",
        "get_open_tickets",
    }
    for tool in tools:
        assert "customer_id" not in tool.args


def test_tools_stay_bound_to_one_customer_even_if_the_model_asks_for_another(
    make_customer, make_invoice
):
    a, b = make_customer(), make_customer()
    mine = make_invoice(a)
    make_invoice(b)
    billing = {t.name: t for t in build_tools(a.id)}["get_billing_history"]

    # A crafted tool call tries to pass someone else's id. It must be ignored.
    result = billing.invoke({"limit": 5, "customer_id": b.id})

    assert [i["id"] for i in result["invoices"]] == [mine.id]


def test_order_tool_cannot_read_another_customers_order(make_customer, make_order):
    a, b = make_customer(), make_customer()
    other = make_order(b)
    order_tool = {t.name: t for t in build_tools(a.id)}["get_order_status"]

    assert "error" in order_tool.invoke({"order_id": other.id})
