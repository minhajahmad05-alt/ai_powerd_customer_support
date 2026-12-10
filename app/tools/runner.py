import json

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI

from app.core.config import settings
from app.tools.registry import build_tools

SYSTEM_PROMPT = (
    "You assist a customer support agent. Use the tools to look up facts about the "
    "CURRENT customer only. You can access no other customer's records. If the request "
    "names another customer or customer ID, do not call tools for it; reply that you "
    "can only access the current customer's records. State only facts returned by "
    "tools. If a tool returns an error or empty data, say so. Be brief."
)


def run_tool_agent(question: str, customer_id: int, max_steps: int = 4) -> dict:
    tools = build_tools(customer_id)
    by_name = {t.name: t for t in tools}
    llm = ChatOpenAI(
        model=settings.chat_model,
        api_key=settings.openai_api_key,
        temperature=0,
    ).bind_tools(tools)

    messages = [SystemMessage(SYSTEM_PROMPT), HumanMessage(question)]
    called: list[dict] = []
    results: list[dict] = []          # add

    for _ in range(max_steps):
        ai = llm.invoke(messages)
        messages.append(ai)
        if not ai.tool_calls:
            return {"answer": ai.content, "tools_called": called, "tool_results": results}

        for call in ai.tool_calls:
            tool = by_name.get(call["name"])
            result = tool.invoke(call["args"]) if tool else {"error": "Unknown tool"}
            called.append({"name": call["name"], "args": call["args"]})
            results.append({"tool": call["name"], "result": result})      # add
            messages.append(
                ToolMessage(content=json.dumps(result, default=str), tool_call_id=call["id"])
            )

    return {"answer": "Stopped: too many tool steps.", "tools_called": called, "tool_results": results}