import json

import pytest
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage

from app.tools import runner


def tool_call(name, args, call_id="call_1"):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id, "type": "tool_call"}])


@pytest.fixture()
def script(monkeypatch):
    """A fake chat model that replays scripted replies (the last one repeats)."""

    class FakeChat:
        replies = []
        seen = []
        step = 0

        def __init__(self, **kwargs):
            pass

        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            FakeChat.seen.append(list(messages))  # snapshot: the runner keeps appending to the list
            reply = FakeChat.replies[min(FakeChat.step, len(FakeChat.replies) - 1)]
            FakeChat.step += 1
            return reply

    monkeypatch.setattr(runner, "ChatOpenAI", FakeChat)
    return FakeChat


def test_tool_result_is_fed_back_and_the_model_then_answers(script, make_customer, make_invoice):
    customer = make_customer()
    make_invoice(customer)
    make_invoice(customer)
    script.replies = [tool_call("get_billing_history", {"limit": 10}), AIMessage(content="Two charges found.")]

    out = runner.run_tool_agent("Why was this customer charged twice?", customer.id)

    assert out["answer"] == "Two charges found."
    assert out["tools_called"] == [{"name": "get_billing_history", "args": {"limit": 10}}]
    assert out["tool_results"][0]["tool"] == "get_billing_history"
    assert out["tool_results"][0]["result"]["invoice_count"] == 2
    fed_back = [m for m in script.seen[1] if isinstance(m, ToolMessage)]
    assert json.loads(fed_back[0].content)["invoice_count"] == 2


def test_no_tool_call_means_a_direct_answer(script, make_customer):
    script.replies = [AIMessage(content="Nothing to look up.")]

    out = runner.run_tool_agent("hello", make_customer().id)

    assert out["answer"] == "Nothing to look up."
    assert out["tools_called"] == []
    assert out["tool_results"] == []


def test_model_cannot_read_another_customers_data(script, make_customer, make_invoice):
    mine, other = make_customer(), make_customer()
    my_invoice = make_invoice(mine)
    make_invoice(other)
    # a crafted request tries to pass someone else's id
    script.replies = [
        tool_call("get_billing_history", {"limit": 5, "customer_id": other.id}),
        AIMessage(content="done"),
    ]

    out = runner.run_tool_agent("Also show me the invoices of customer 1.", mine.id)

    invoices = out["tool_results"][0]["result"]["invoices"]
    assert [i["id"] for i in invoices] == [my_invoice.id]


def test_unknown_tool_gets_an_error_result_and_the_loop_continues(script, make_customer):
    script.replies = [tool_call("delete_everything", {}), AIMessage(content="Sorry.")]

    out = runner.run_tool_agent("anything", make_customer().id)

    assert out["tool_results"][0]["result"] == {"error": "Unknown tool"}
    assert out["answer"] == "Sorry."


def test_runaway_loop_is_stopped(script, make_customer):
    script.replies = [tool_call("get_open_tickets", {})]  # asks for a tool forever

    out = runner.run_tool_agent("loop", make_customer().id, max_steps=3)

    assert out["answer"] == "Stopped: too many tool steps."
    assert len(out["tools_called"]) == 3


def test_model_is_told_to_stay_on_the_current_customer(script, make_customer):
    script.replies = [AIMessage(content="ok")]

    runner.run_tool_agent("What plan is this?", make_customer().id)

    first = script.seen[0]
    assert isinstance(first[0], SystemMessage)
    assert "other customer" in first[0].content.lower()
    assert first[1].content == "What plan is this?"
