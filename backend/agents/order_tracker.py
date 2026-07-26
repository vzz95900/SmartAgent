"""
Order Tracker Agent — Looks up order status and provides tracking information.
"""

from datetime import datetime
from backend.agents.state import AgentState
from backend.database import SessionLocal
from backend.models import Order, Customer
from backend.config import format_price


def handle_order_status(state: AgentState) -> AgentState:
    """
    LangGraph node: Look up order status and return tracking info.
    """
    db = SessionLocal()
    try:
        customer_id = state["customer_id"]
        entities = state.get("entities", {})
        order_number = entities.get("order_number")

        order = None

        # Strategy 1: Look up by specific order number
        if order_number:
            order = db.query(Order).filter(
                Order.order_number == order_number,
                Order.customer_id == customer_id,
            ).first()

            if not order:
                # Check if order exists but belongs to different customer
                other_order = db.query(Order).filter(Order.order_number == order_number).first()
                if other_order:
                    state["agent_response"] = (
                        f"I found order {order_number}, but it doesn't seem to be associated with your account. "
                        f"Could you double-check the order number? 🤔"
                    )
                    state["action_taken"] = "order_lookup_wrong_customer"
                    state["tools_used"] = state.get("tools_used", []) + ["order_db_lookup"]
                    return state
                else:
                    state["agent_response"] = (
                        f"I couldn't find order {order_number} in our system. "
                        f"Please check the order number and try again. "
                        f"Order numbers look like ORD-1001. 📋"
                    )
                    state["action_taken"] = "order_not_found"
                    state["tools_used"] = state.get("tools_used", []) + ["order_db_lookup"]
                    return state

        # Strategy 2: Find most recent order for the customer
        if not order:
            order = (
                db.query(Order)
                .filter(Order.customer_id == customer_id)
                .order_by(Order.ordered_at.desc())
                .first()
            )

        if not order:
            state["agent_response"] = (
                f"I don't see any orders on your account yet. "
                f"Would you like help finding a product? 🛒"
            )
            state["action_taken"] = "no_orders_found"
            state["tools_used"] = state.get("tools_used", []) + ["order_db_lookup"]
            return state

        # Build response based on order status
        response = _build_order_response(order, state.get("customer_name", ""))
        state["agent_response"] = response
        state["action_taken"] = f"order_status_lookup:{order.order_number}"
        state["tools_used"] = state.get("tools_used", []) + ["order_db_lookup"]

    except Exception as e:
        state["agent_response"] = (
            "I'm having a little trouble looking up your order right now. "
            "Let me connect you with our support team for quick help! 🙏"
        )
        state["needs_escalation"] = True
        state["escalation_reason"] = f"Order lookup failed: {str(e)}"
        state["error"] = str(e)

    finally:
        db.close()

    return state


def _build_order_response(order: Order, customer_name: str) -> str:
    """Build a friendly, detailed order status response."""
    name_greeting = f"{customer_name}, here's " if customer_name else "Here's "
    now = datetime.utcnow()

    status_messages = {
        "placed": (
            f"📦 {name_greeting}the update on your order **{order.order_number}**:\n\n"
            f"• **Product**: {order.product_name}\n"
            f"• **Amount**: {format_price(order.amount)}\n"
            f"• **Status**: Order Placed ✅\n"
            f"• **Ordered on**: {order.ordered_at.strftime('%B %d, %Y') if order.ordered_at else 'N/A'}\n\n"
            f"Your order has been received and is being processed. "
            f"It should be shipped within the next 24 hours! 🚀"
        ),
        "confirmed": (
            f"📦 {name_greeting}the update on your order **{order.order_number}**:\n\n"
            f"• **Product**: {order.product_name}\n"
            f"• **Amount**: {format_price(order.amount)}\n"
            f"• **Status**: Confirmed ✅\n"
            f"• **Ordered on**: {order.ordered_at.strftime('%B %d, %Y') if order.ordered_at else 'N/A'}\n\n"
            f"Great news! Your order is confirmed and being prepared for dispatch. "
            f"You'll receive a tracking number once it ships! 📨"
        ),
        "shipped": _build_shipped_response(order, name_greeting, now),
        "out_for_delivery": (
            f"🚚 {name_greeting}exciting news about order **{order.order_number}**!\n\n"
            f"• **Product**: {order.product_name}\n"
            f"• **Amount**: {format_price(order.amount)}\n"
            f"• **Status**: Out for Delivery! 🎉\n"
            f"• **Tracking**: {order.tracking_number or 'N/A'}\n\n"
            f"Your package is on its way to you right now! "
            f"Please keep your phone handy as the delivery partner may call. 📱"
        ),
        "delivered": (
            f"✅ {name_greeting}the info on order **{order.order_number}**:\n\n"
            f"• **Product**: {order.product_name}\n"
            f"• **Amount**: {format_price(order.amount)}\n"
            f"• **Status**: Delivered ✅\n"
            f"• **Delivered on**: {order.delivered_at.strftime('%B %d, %Y') if order.delivered_at else 'N/A'}\n\n"
            f"This order has been delivered! I hope you're enjoying your purchase. 😊\n"
            f"Is there anything else I can help you with?"
        ),
        "cancelled": (
            f"📦 {name_greeting}the info on order **{order.order_number}**:\n\n"
            f"• **Product**: {order.product_name}\n"
            f"• **Amount**: {format_price(order.amount)}\n"
            f"• **Status**: Cancelled ❌\n\n"
            f"This order was cancelled. If you didn't initiate this cancellation or need help, "
            f"I'm here for you! Would you like to reorder? 🛒"
        ),
        "returned": (
            f"📦 {name_greeting}the info on order **{order.order_number}**:\n\n"
            f"• **Product**: {order.product_name}\n"
            f"• **Amount**: {format_price(order.amount)}\n"
            f"• **Status**: Returned 📦↩️\n\n"
            f"This order has been returned. Your refund should be processed within 5-7 business days. "
            f"Need anything else? 😊"
        ),
    }

    return status_messages.get(order.status, (
        f"📦 Order **{order.order_number}** for {order.product_name} — "
        f"Status: **{order.status}**. Need more details?"
    ))


def _build_shipped_response(order: Order, name_greeting: str, now: datetime) -> str:
    """Build shipped status response with delay detection."""
    base = (
        f"🚚 {name_greeting}the update on order **{order.order_number}**:\n\n"
        f"• **Product**: {order.product_name}\n"
        f"• **Amount**: {format_price(order.amount)}\n"
        f"• **Status**: Shipped 📦\n"
        f"• **Tracking**: {order.tracking_number or 'N/A'}\n"
    )

    if order.estimated_delivery:
        est = order.estimated_delivery
        base += f"• **Estimated Delivery**: {est.strftime('%B %d, %Y')}\n"

        # Check if order is delayed
        if est < now and order.status != "delivered":
            days_late = (now - est).days
            base += (
                f"\n⚠️ I notice your order is running **{days_late} day(s) behind** the estimated delivery date. "
                f"I sincerely apologize for the inconvenience! "
                f"I've flagged this for priority handling. "
                f"If it doesn't arrive within the next 2 days, we'll arrange an express re-shipment or a full refund — your choice. 🙏"
            )
        else:
            days_left = (est - now).days
            if days_left <= 1:
                base += f"\n🎉 Your package should arrive **tomorrow or today**! Almost there!"
            else:
                base += f"\n📅 Your package should arrive in about **{days_left} days**."
    else:
        base += "\n📅 Estimated delivery will be updated once the carrier processes the package."

    return base
