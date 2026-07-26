"""
Escalation Agent — Generates conversation summary, creates support ticket,
and routes to human agent.
"""

import google.generativeai as genai

from backend.agents.state import AgentState
from backend.database import SessionLocal
from backend.models import Ticket, Conversation
from backend.config import settings


SUMMARY_PROMPT = """Summarize this customer support conversation concisely for a human agent handover.

Include:
1. Customer name and key details
2. Main issue/request
3. Customer sentiment (positive/neutral/negative/angry)
4. What the AI agent already tried or offered
5. Why escalation is needed

Keep it under 150 words. Be factual and professional.

Customer Name: {customer_name}
Customer Intent: {intent}
Customer Sentiment: {sentiment}
Escalation Reason: {escalation_reason}

Conversation:
{chat_history}

Current Message: {message}

Summary for human agent:"""


def handle_escalation(state: AgentState) -> AgentState:
    """
    LangGraph node: Generate summary, create ticket, hand off to human.
    """
    db = SessionLocal()
    try:
        customer_name = state.get("customer_name", "Customer")
        conversation_id = state["conversation_id"]
        intent = state.get("intent", "unknown")
        sentiment = state.get("sentiment", "neutral")
        escalation_reason = state.get("escalation_reason", "Complex query requiring human attention")
        message = state["message"]
        chat_history = state.get("chat_history", [])

        # Generate conversation summary via Gemini
        summary = _generate_summary(
            customer_name, intent, sentiment, escalation_reason,
            message, chat_history
        )

        # Determine priority
        priority = _determine_priority(sentiment, escalation_reason, chat_history)

        # Determine category
        category = intent if intent != "unknown" else "general_inquiry"

        # Create escalation ticket
        ticket = Ticket(
            conversation_id=conversation_id,
            priority=priority,
            category=category,
            summary=summary,
            status="open",
        )
        db.add(ticket)

        # Update conversation status
        conversation = db.query(Conversation).filter(
            Conversation.id == conversation_id
        ).first()
        if conversation:
            conversation.status = "escalated"

        db.commit()

        # Build empathetic response
        eta_map = {
            "critical": "within 30 minutes",
            "high": "within 1-2 hours",
            "medium": "within 2-4 hours",
            "low": "within 4-6 hours",
        }
        eta = eta_map.get(priority, "within 2-4 hours")

        state["agent_response"] = (
            f"I completely understand your concern, {customer_name}, and I want to make sure you get the best possible help. 🙏\n\n"
            f"I've created a **priority support ticket** for you:\n\n"
            f"🎫 **Ticket Priority**: {priority.upper()}\n"
            f"⏰ **Expected Response**: {eta}\n"
            f"📋 **Category**: {category.replace('_', ' ').title()}\n\n"
            f"A human support specialist will review your case and reach out to you "
            f"via email or phone. They'll have the full context of our conversation.\n\n"
            f"I'm sorry I couldn't fully resolve this myself, but I assure you "
            f"our team will take great care of you! ❤️"
        )
        state["action_taken"] = f"escalated:{priority}:{category}"
        state["needs_escalation"] = False  # Escalation has been handled
        state["tools_used"] = state.get("tools_used", []) + [
            "gemini_summary", "ticket_creation", "escalation"
        ]

    except Exception as e:
        state["agent_response"] = (
            f"I've noted your concern, {state.get('customer_name', '')}. "
            f"Our support team will get back to you within 2-4 hours. "
            f"I apologize for any inconvenience. 🙏"
        )
        state["error"] = str(e)

    finally:
        db.close()

    return state


def _generate_summary(
    customer_name: str, intent: str, sentiment: str,
    escalation_reason: str, message: str, chat_history: list[dict]
) -> str:
    """Generate a concise conversation summary using Gemini."""
    try:
        history_text = ""
        for msg in chat_history[-10:]:
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            history_text += f"{role}: {content}\n"

        model = genai.GenerativeModel(settings.GEMINI_MODEL)
        prompt = SUMMARY_PROMPT.format(
            customer_name=customer_name,
            intent=intent,
            sentiment=sentiment,
            escalation_reason=escalation_reason,
            chat_history=history_text or "(First message)",
            message=message,
        )

        response = model.generate_content(prompt)
        return response.text.strip()

    except Exception:
        # Fallback: generate a basic summary
        return (
            f"Customer: {customer_name}\n"
            f"Intent: {intent}\n"
            f"Sentiment: {sentiment}\n"
            f"Reason: {escalation_reason}\n"
            f"Last message: {message[:200]}"
        )


def _determine_priority(
    sentiment: str, escalation_reason: str, chat_history: list[dict]
) -> str:
    """Determine ticket priority based on sentiment, reason, and history."""
    reason_lower = escalation_reason.lower()

    # CRITICAL: legal threats, safety issues
    critical_keywords = ["legal", "lawyer", "court", "sue", "safety", "fire", "injury", "harm"]
    if any(kw in reason_lower for kw in critical_keywords):
        return "critical"

    # HIGH: angry customer with 3+ messages, or repeated contact
    customer_messages = [m for m in chat_history if m.get("role") == "customer"]
    if sentiment == "angry" and len(customer_messages) >= 3:
        return "high"
    if sentiment == "angry":
        return "high"

    # MEDIUM: complex queries AI can't resolve
    if any(kw in reason_lower for kw in ["failed", "error", "complex", "unable"]):
        return "medium"

    # LOW: feature requests, general feedback
    return "low"
