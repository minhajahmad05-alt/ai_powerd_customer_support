from datetime import datetime, timedelta
from decimal import Decimal

from app.services import billing_service

T0 = datetime(2026, 11, 29, 12, 0)


def _duplicates(db, customer):
    invoices = billing_service.list_invoices(db, customer.id)
    return billing_service.find_duplicate_charges(invoices)


def test_charge_repeated_minutes_apart_is_flagged(db, make_customer, make_order, make_invoice):
    c = make_customer()
    o = make_order(c)
    make_invoice(c, order=o, issued_at=T0)
    make_invoice(c, order=o, issued_at=T0 + timedelta(minutes=4))

    dups = _duplicates(db, c)

    assert len(dups) == 1
    assert dups[0]["minutes_apart"] == 4
    assert dups[0]["order_id"] == o.id
    assert Decimal(dups[0]["amount"]) == Decimal("29.00")


def test_monthly_renewals_are_not_duplicates(db, make_customer, make_order, make_invoice):
    c = make_customer()
    o = make_order(c)
    for days in (0, 30, 60):
        make_invoice(c, order=o, issued_at=T0 + timedelta(days=days))

    assert _duplicates(db, c) == []


def test_failed_invoice_is_not_a_duplicate(db, make_customer, make_order, make_invoice):
    c = make_customer()
    o = make_order(c)
    make_invoice(c, order=o, issued_at=T0)
    make_invoice(c, order=o, issued_at=T0 + timedelta(minutes=5), status="failed")

    assert _duplicates(db, c) == []


def test_different_amounts_are_not_duplicates(db, make_customer, make_order, make_invoice):
    c = make_customer()
    o = make_order(c)
    make_invoice(c, order=o, issued_at=T0, amount=Decimal("29.00"))
    make_invoice(c, order=o, issued_at=T0 + timedelta(minutes=5), amount=Decimal("15.00"))

    assert _duplicates(db, c) == []


def test_list_invoices_is_newest_first_and_respects_limit(db, make_customer, make_invoice):
    c = make_customer()
    oldest = make_invoice(c, issued_at=T0)
    middle = make_invoice(c, issued_at=T0 + timedelta(days=1))
    newest = make_invoice(c, issued_at=T0 + timedelta(days=2))

    result = billing_service.list_invoices(db, c.id, limit=2)

    assert [i.id for i in result] == [newest.id, middle.id]
    assert oldest.id not in [i.id for i in result]


def test_list_invoices_only_returns_that_customers_invoices(db, make_customer, make_invoice):
    a, b = make_customer(), make_customer()
    mine = make_invoice(a)
    make_invoice(b)

    result = billing_service.list_invoices(db, a.id)

    assert [i.id for i in result] == [mine.id]
