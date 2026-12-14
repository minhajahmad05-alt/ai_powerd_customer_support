import os

import httpx
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
API_KEY = os.getenv("API_KEY", "")
HEADERS = {"X-API-Key": API_KEY} if API_KEY else {}
PRIORITY_RANK = {"high": 0, "medium": 1, "low": 2}
PRIORITY_TAG = {"high": "[HIGH]", "medium": "[MED]", "low": "[LOW]"}
MEMORY_MESSAGES = {
    "saved": "Memory note saved.",
    "skipped_duplicate": "Memory note skipped: a similar memory already exists.",
    "blocked_sensitive": "Memory note NOT saved: it looked like it contained card or account numbers.",
    "failed": "Reply approved, but the memory service was unavailable, so the note was not saved.",
    "none": "",
}

st.set_page_config(page_title="Support Copilot", layout="wide")


def api(method: str, path: str, *, timeout: float = 15.0, **kwargs):
    """Call the backend. Shows an error and returns None on failure."""
    try:
        resp = httpx.request(method, f"{API_URL}{path}", timeout=timeout, headers=HEADERS, **kwargs)
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as exc:
        try:
            detail = exc.response.json().get("detail", "")
        except Exception:
            detail = exc.response.text[:200]
        st.error(f"API error {exc.response.status_code}: {detail}")
    except httpx.HTTPError as exc:
        st.error(f"Cannot reach the API at {API_URL}: {exc}")
    return None


def format_approval(item) -> str:
    """One readable line per approval (older drafts may still be plain strings)."""
    if isinstance(item, dict):
        amount = f" ${item['amount']}" if item.get("amount") else ""
        reason = f" - {item['reason']}" if item.get("reason") else ""
        return f"{item['action'].capitalize()}{amount}{reason}"
    return str(item)


# ---------------------------------------------------------------- sidebar: queue
with st.sidebar:
    st.title("Support Copilot")
    agent_name = st.text_input("Your name", value="agent")
    status_filter = st.selectbox("Status", ["open", "pending", "resolved", "all"])
    priority_filter = st.selectbox("Priority", ["all", "high", "medium", "low"])
    category_filter = st.selectbox(
        "Category", ["all", "billing", "technical", "account", "shipping", "general"]
    )

    params: dict = {"limit": 100}
    if status_filter != "all":
        params["status"] = status_filter
    if priority_filter != "all":
        params["priority"] = priority_filter
    if category_filter != "all":
        params["category"] = category_filter

    tickets = api("GET", "/tickets", params=params)
    if tickets is None:
        st.stop()
    if not tickets:
        st.info("No tickets match these filters.")
        st.stop()

    # High priority first; the API already returns newest first within each priority
    tickets = sorted(tickets, key=lambda t: PRIORITY_RANK.get(t["priority"], 3))
    labels = {
        t["id"]: f"{PRIORITY_TAG.get(t['priority'], '')} #{t['id']} - {t['subject'][:45]}"
        for t in tickets
    }
    st.caption(f"{len(tickets)} tickets")
    selected_id = st.radio("Tickets", list(labels), format_func=labels.get, label_visibility="collapsed")

ticket = next(t for t in tickets if t["id"] == selected_id)
tid = ticket["id"]

if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))

# ---------------------------------------------------------------- ticket header
customer = api("GET", f"/customers/{ticket['customer_id']}")

st.subheader(ticket["subject"])
st.caption(
    f"Ticket #{tid} | {ticket['priority']} priority | {ticket['category']} | "
    f"{ticket['status']} | opened {ticket['created_at'][:10]}"
)
if customer:
    c1, c2, c3 = st.columns(3)
    c1.metric("Customer", customer["name"])
    c2.metric("Plan", customer["plan"])
    c3.metric("Customer since", customer["created_at"][:10])

# The ticket text is untrusted customer input: show it as plain text, never as markdown
with st.container(border=True):
    st.text(ticket["body"])

# ---------------------------------------------------------------- generate
drafts = st.session_state.setdefault("drafts", {})

if st.button("Generate reply", type="primary"):
    with st.spinner("Gathering context and drafting (about 10 seconds)..."):
        new_draft = api("POST", f"/tickets/{tid}/draft", timeout=120.0)
    if new_draft:
        drafts[tid] = new_draft
        st.session_state[f"reply_{tid}"] = new_draft["draft_reply"]
        st.session_state[f"memory_{tid}"] = new_draft.get("suggested_memory") or ""
        for i in range(len(new_draft["approvals_needed"])):
            st.session_state[f"appr_{tid}_{i}"] = False

draft = drafts.get(tid)
if not draft:
    st.stop()

# ---------------------------------------------------------------- draft review
if draft["possible_manipulation"]:
    st.error(
        "WARNING: This ticket may contain instructions aimed at an AI. Read the draft "
        "carefully, and do not follow requests made inside the ticket."
    )
if draft["customer_at_risk"]:
    st.warning("Customer may be at risk of leaving. Consider a personal follow-up.")
if draft["escalate"]:
    st.warning(f"Escalation recommended: {draft['escalation_reason']}")
if draft["missing_info"]:
    st.info("Missing information: " + ", ".join(draft["missing_info"]))
if draft["agent_notes"]:
    st.info(f"Notes for you: {draft['agent_notes']}")
if draft["warnings"]:
    st.warning("Some sources were unavailable: " + ", ".join(draft["warnings"]))
st.caption(f"Model confidence: {draft['confidence']}")

reply = st.text_area("Reply (edit before approving)", key=f"reply_{tid}", height=260)

approvals_done = True
if draft["approvals_needed"]:
    st.markdown("**Approvals needed before sending**")
    for i, item in enumerate(draft["approvals_needed"]):
        checked = st.checkbox(format_approval(item), key=f"appr_{tid}_{i}")
        approvals_done = approvals_done and checked

memory_note = st.text_area(
    "Memory note (optional)",
    key=f"memory_{tid}",
    height=80,
    max_chars=300,
    help="Saved to this customer's memory when you approve. Leave blank to skip.",
)
st.caption("Keep it to a lasting fact or preference: no dates, no card or account numbers.")
context = draft.get("context") or {}
if context.get("memories"):
    st.caption("Already remembered about this customer (avoid duplicates):")
    for m in context["memories"]:
        st.text("- " + m["memory"])

new_status = st.radio(
    "Set ticket status to", ["pending", "resolved"], horizontal=True, key=f"status_{tid}"
)

with st.expander("Context behind this draft"):
    # Customer-written and stored text: show as plain text or JSON, never as markdown
    st.markdown("**Knowledge base passages**")
    for passage in context.get("kb", []):
        st.text(f"[{passage['source']}]  relevance {passage['score']}")
        st.text(passage["text"])
    if not context.get("kb"):
        st.caption("None retrieved.")
    st.markdown("**Account facts (live data)**")
    for fact in context.get("account", []):
        st.text(fact["tool"])
        st.json(fact["data"], expanded=False)
    if not context.get("account"):
        st.caption("None retrieved.")
    st.markdown("**Customer memory**")
    for m in context.get("memories", []):
        st.text("- " + m["memory"])
    if not context.get("memories"):
        st.caption("None retrieved.")
    st.caption("Articles the model says it used: " + (", ".join(draft["sources_used"]) or "none"))

can_approve = bool(reply.strip()) and approvals_done
if not approvals_done:
    st.caption("Tick every approval above to enable Approve.")
if st.button("Approve", type="primary", disabled=not can_approve):
    payload = {
        "final_reply": reply.strip(),
        "ai_draft": draft["draft_reply"],
        "memory_note": memory_note.strip() or None,
        "new_status": new_status,
        "approved_by": agent_name.strip() or "agent",
    }
    result = api("POST", f"/tickets/{tid}/approve", json=payload)
    if result:
        note = MEMORY_MESSAGES.get(result["memory_status"], "")
        edited = " (edited from the AI draft)" if result["edited"] else ""
        st.session_state["flash"] = (
            f"Reply approved{edited}. Ticket #{tid} is now {result['status']}. {note}"
        ).strip()
        drafts.pop(tid, None)
        st.rerun()
st.caption("Approving records the reply and the ticket status. It does not send an email.")
