from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.tools import crm_tools


class NoArgs(BaseModel):
    """This tool takes no arguments."""


class BillingArgs(BaseModel):
    limit: int = Field(10, ge=1, le=20, description="How many recent invoices to return")


class OrderArgs(BaseModel):
    order_id: int = Field(..., description="Numeric order id, as given in the ticket or invoice")


def build_tools(customer_id: int) -> list[StructuredTool]:
    """Tools bound to ONE customer. The model never sees or sets customer_id,
    so a crafted ticket cannot make it read another customer's data."""

    def customer_profile() -> dict:
        return crm_tools.get_customer_profile(customer_id)

    def billing_history(limit: int = 10) -> dict:
        return crm_tools.get_billing_history(customer_id, limit)

    def order_status(order_id: int) -> dict:
        return crm_tools.get_order_status(customer_id, order_id)

    def open_tickets() -> dict:
        return crm_tools.get_open_tickets(customer_id)

    return [
        StructuredTool.from_function(
            func=customer_profile,
            name="get_customer_profile",
            description=(
                "Get this customer's name, plan (free/pro/enterprise), signup date and "
                "total ticket count. Use to tailor the reply to their plan or to see "
                "whether they contact support often."
            ),
            args_schema=NoArgs,
        ),
        StructuredTool.from_function(
            func=billing_history,
            name="get_billing_history",
            description=(
                "Get this customer's recent invoices with flags for duplicate charges "
                "and failed payments. Use for ANY question about charges, double "
                "billing, refunds or payment problems. Not for order or shipping status."
            ),
            args_schema=BillingArgs,
        ),
        StructuredTool.from_function(
            func=order_status,
            name="get_order_status",
            description=(
                "Get the status, amount and date of one specific order. Use only when "
                "an order id is known from the ticket. Returns an error if the order "
                "does not belong to this customer."
            ),
            args_schema=OrderArgs,
        ),
        StructuredTool.from_function(
            func=open_tickets,
            name="get_open_tickets",
            description=(
                "List this customer's open or pending tickets (id, subject, priority, "
                "age in days). Use to check for repeated or overlapping issues."
            ),
            args_schema=NoArgs,
        ),
    ]