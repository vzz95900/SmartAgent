"""
Refund Agent — Handles return requests, refund processing, and policy checks.
6-step flow: Find order → Check policy (RAG) → Validate window → Process/Reject.
"""

from datetime import datetime
import google.generativeai as genai

from backend.agents.state import AgentState
from backend.database import SessionLocal
from backend.models import Order, RefundRequest
from backend.knowledge.knowledge_base import KnowledgeBase
from backend.config import settings, format_price


# Return window by category (in days)
RETURN_WINDOWS = {
    "electronics": 15,
    "clothing": 30,
    "footwear": 30,
    "home": 20,
    "accessories": 20,
}


def handle_refund(state: AgentState) -> AgentState:
    """
    LangGraph node: Process refund/return requests.
    """
    db = SessionLocal()
    try:
        customer_id = state["customer_id"]
        customer_name = state.get("customer_name", "")
        entities = state.get("entities", {})
        message = state["message"]

        # Step 1: Find the order
        order = _find_order(db, customer_id, entities)
        if not order:
            state["agent_response"] = (
                f"I'd love to help you with a return, {customer_name}! "
                f"Could you please share the order number (e.g., ORD-1001)? "
                f"Or I can look up your recent orders if you'd prefer. 📋"
            )
            state["action_taken"] = "refund_order_not_found"
            state["tools_used"] = state.get("tools_used", []) + ["order_db_lookup"]
            return state

        # Step 2: Check if already returned/cancelled
        if order.status in ("returned", "cancelled"):
            state["agent_response"] = (
                f"Order **{order.order_number}** ({order.product_name}) has already been "
                f"**{order.status}**. {'A refund should already be in process.' if order.status == 'returned' else 'No refund is applicable for cancelled orders before shipping.'}\n\n"
                f"Would you like help with something else? 😊"
            )
            state["action_taken"] = f"refund_already_{order.status}"
            return state

        # Step 3: RAG search policies for eligibility
        kb = KnowledgeBase.get_instance()
        policy_context = kb.hybrid_search(
            f"return refund policy {order.product_name}",
            "policies",
            top_k=3,
        )
        state["retrieved_context"] = policy_context

        # Step 4: Check return window
        category = _determine_category(order.product_name)
        return_window = RETURN_WINDOWS.get(category, 20)

        delivery_date = order.delivered_at or order.ordered_at
        days_since = (datetime.utcnow() - delivery_date).days if delivery_date else 999

        is_within_window = days_since <= return_window
        is_defective = _check_if_defective(message)

        # Step 5: Process based on eligibility
        if order.status not in ("delivered",):
            # Order hasn't been delivered yet
            if order.status in ("placed", "confirmed"):
                state["agent_response"] = (
                    f"Your order **{order.order_number}** ({order.product_name}) hasn't been shipped yet! "
                    f"Instead of a return, I can cancel it for you right now with a full refund. "
                    f"Would you like me to cancel this order? 🤔"
                )
                state["action_taken"] = "refund_offer_cancellation"
            else:
                state["agent_response"] = (
                    f"Your order **{order.order_number}** is currently **{order.status}** and hasn't been delivered yet. "
                    f"A return can only be initiated after delivery. "
                    f"Would you like to refuse delivery instead? That works like a return! 📦"
                )
                state["action_taken"] = "refund_not_delivered_yet"
            state["tools_used"] = state.get("tools_used", []) + ["order_db_lookup", "policy_rag"]
            return state

        if is_within_window:
            # Eligible for return! Process it
            refund = RefundRequest(
                order_id=order.id,
                customer_id=customer_id,
                reason=message,
                amount=order.amount,
                status="approved",
            )
            db.add(refund)
            order.status = "returned"
            db.commit()

            state["agent_response"] = (
                f"Great news, {customer_name}! ✅ Your return request has been **approved**!\n\n"
                f"📦 **Order**: {order.order_number}\n"
                f"🛍️ **Product**: {order.product_name}\n"
                f"💰 **Refund Amount**: {format_price(order.amount)}\n"
                f"⏳ **Refund Timeline**: 5-7 business days to your original payment method\n\n"
                f"We'll arrange a free pickup of the product within 24-48 hours. "
                f"Please keep the product in its original packaging. "
                f"Is there anything else I can help with? 😊"
            )
            state["action_taken"] = f"refund_approved:{order.order_number}"

        elif is_defective:
            # Outside window but defective — check past tickets for precedent
            ticket_context = kb.hybrid_search(
                "defective product return outside window",
                "past_tickets",
                top_k=3,
            )
            state["retrieved_context"].extend(ticket_context)

            # Defective items get approved regardless of window
            refund = RefundRequest(
                order_id=order.id,
                customer_id=customer_id,
                reason=f"DEFECTIVE: {message}",
                amount=order.amount,
                status="approved",
            )
            db.add(refund)
            order.status = "returned"
            db.commit()

            state["agent_response"] = (
                f"I'm really sorry about the defective product, {customer_name}! 😟\n\n"
                f"Since the product is defective, I've **approved your return** regardless of the standard return window.\n\n"
                f"📦 **Order**: {order.order_number}\n"
                f"🛍️ **Product**: {order.product_name}\n"
                f"💰 **Full Refund**: {format_price(order.amount)}\n"
                f"⏳ **Refund Timeline**: 5-7 business days\n\n"
                f"We'll arrange a free pickup and also send you a **10% discount coupon** for your next order "
                f"as an apology for the inconvenience. 🙏"
            )
            state["action_taken"] = f"refund_approved_defective:{order.order_number}"

        else:
            # Outside return window — offer alternatives
            ticket_context = kb.hybrid_search(
                f"return outside window {category} alternatives",
                "past_tickets",
                top_k=3,
            )

            state["agent_response"] = (
                f"I understand you'd like to return your {order.product_name}, {customer_name}. "
                f"Let me be transparent about the situation:\n\n"
                f"📅 **Delivered**: {days_since} days ago\n"
                f"⏰ **Return Window**: {return_window} days for {category}\n"
                f"❌ Unfortunately, the standard return window has passed.\n\n"
                f"However, here are some alternatives I can offer:\n\n"
                f"1️⃣ **Store Credit**: I can issue store credit worth **{format_price(order.amount * 0.15)}** (15% of order value) as a goodwill gesture\n"
                f"2️⃣ **Exchange**: We can arrange an exchange for a different product, with you paying any price difference\n"
                f"3️⃣ **Escalate**: I can connect you with our senior support team to review your case personally\n\n"
                f"Which option would you prefer? 🤔"
            )
            state["action_taken"] = f"refund_outside_window:{order.order_number}:{days_since}days"

        state["tools_used"] = state.get("tools_used", []) + [
            "order_db_lookup", "policy_rag", "refund_processing"
        ]

    except Exception as e:
        state["agent_response"] = (
            "I'm having trouble processing your return request right now. "
            "Let me connect you with our support team who can help immediately! 🙏"
        )
        state["needs_escalation"] = True
        state["escalation_reason"] = f"Refund processing failed: {str(e)}"
        state["error"] = str(e)

    finally:
        db.close()

    return state


def _find_order(db, customer_id: str, entities: dict):
    """Find the order based on entities or most recent."""
    order_number = entities.get("order_number")

    if order_number:
        return db.query(Order).filter(
            Order.order_number == order_number,
            Order.customer_id == customer_id,
        ).first()

    # Find most recent delivered order (most likely candidate for return)
    return (
        db.query(Order)
        .filter(
            Order.customer_id == customer_id,
            Order.status == "delivered",
        )
        .order_by(Order.delivered_at.desc())
        .first()
    )


def _determine_category(product_name: str) -> str:
    """Determine product category from product name."""
    name_lower = product_name.lower()

    electronics_keywords = ["headphone", "earbuds", "watch", "power bank", "tablet", "smartwatch", "earphone"]
    clothing_keywords = ["t-shirt", "tshirt", "jacket", "jeans", "hoodie"]
    footwear_keywords = ["shoes", "sneakers", "running"]
    home_keywords = ["backpack", "bottle", "lamp", "cushion"]
    accessories_keywords = ["sunglasses", "glasses"]

    for kw in electronics_keywords:
        if kw in name_lower:
            return "electronics"
    for kw in clothing_keywords:
        if kw in name_lower:
            return "clothing"
    for kw in footwear_keywords:
        if kw in name_lower:
            return "footwear"
    for kw in home_keywords:
        if kw in name_lower:
            return "home"
    for kw in accessories_keywords:
        if kw in name_lower:
            return "accessories"

    return "home"  # Default


def _check_if_defective(message: str) -> bool:
    """Check if the customer's message indicates a defective product."""
    defect_keywords = [
        "defective", "broken", "not working", "doesn't work", "stopped working",
        "damaged", "faulty", "malfunction", "dead", "won't turn on",
        "won't charge", "cracked", "dent", "scratch", "missing parts",
        "wrong item", "wrong product", "different product",
    ]
    text_lower = message.lower()
    return any(kw in text_lower for kw in defect_keywords)
