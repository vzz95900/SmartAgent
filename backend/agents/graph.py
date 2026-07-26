"""
Main LangGraph Agent Graph — Orchestrates the entire agent pipeline.
Defines the state machine with conditional routing between agent nodes.
"""

import time
import google.generativeai as genai
from langgraph.graph import StateGraph, END

from backend.agents.state import AgentState
from backend.agents.intent_router import classify_intent
from backend.agents.sentiment import analyze_sentiment
from backend.agents.order_tracker import handle_order_status
from backend.agents.refund_agent import handle_refund
from backend.agents.product_qa import handle_product_qa
from backend.agents.escalation_agent import handle_escalation
from backend.agents.external_tracker import handle_external_tracking
from backend.config import settings
from backend.database import SessionLocal
from backend.models import Customer


# ─── Node Functions ──────────────────────────────────────────────

def analyze_sentiment_node(state: AgentState) -> AgentState:
    """Node: Analyze sentiment of the customer's message."""
    message = state["message"]
    chat_history = state.get("chat_history", [])

    # Count customer messages in this conversation
    customer_msg_count = sum(1 for m in chat_history if m.get("role") == "customer")

    result = analyze_sentiment(message, customer_msg_count)

    state["sentiment"] = result["sentiment"]
    state["sentiment_score"] = result["score"]

    # If sentiment analysis flags escalation
    if result.get("needs_escalation"):
        state["needs_escalation"] = True
        state["escalation_reason"] = (
            f"Customer angry after {customer_msg_count}+ messages. "
            f"Anger signals: {', '.join(result.get('anger_signals', []))}"
        )

    state["tools_used"] = state.get("tools_used", []) + ["sentiment_analysis"]
    return state


def handle_greeting(state: AgentState) -> AgentState:
    """Node: Handle greeting messages."""
    customer_name = state.get("customer_name", "")
    name_text = customer_name if customer_name else "there"

    state["agent_response"] = (
        f"Hey {name_text}! 👋 Welcome to SmartShop Support!\n\n"
        f"I'm your AI assistant and I can help you with:\n\n"
        f"🔍 **Track your orders** — just share your order number or ask about your latest order\n"
        f"↩️ **Returns & Refunds** — I'll check eligibility and process it instantly\n"
        f"🛍️ **Product info** — ask me anything about our products\n"
        f"💬 **Any other questions** — I'm here to help!\n\n"
        f"What can I do for you today? 😊"
    )
    state["action_taken"] = "greeting"
    return state


def handle_thanks(state: AgentState) -> AgentState:
    """Node: Handle thank you messages."""
    customer_name = state.get("customer_name", "")
    name_text = customer_name if customer_name else "there"

    state["agent_response"] = (
        f"You're very welcome, {name_text}! 😊 "
        f"I'm glad I could help. If you ever need anything else, "
        f"don't hesitate to reach out. Have a wonderful day! ✨"
    )
    state["action_taken"] = "thanks_response"
    return state


def handle_account(state: AgentState) -> AgentState:
    """Node: Handle account-related queries."""
    customer_name = state.get("customer_name", "")
    message_lower = state["message"].lower()

    if any(kw in message_lower for kw in ["password", "login", "forgot"]):
        state["agent_response"] = (
            f"I can help with that, {customer_name}! 🔐\n\n"
            f"To reset your password:\n"
            f"1. Go to the login page\n"
            f"2. Click **'Forgot Password'**\n"
            f"3. Enter your registered email\n"
            f"4. Check your inbox for the reset link\n\n"
            f"If you don't receive the email within 5 minutes, check your spam folder. "
            f"Still having trouble? I can escalate this to our account team! 💪"
        )
    elif any(kw in message_lower for kw in ["address", "phone", "update", "change"]):
        state["agent_response"] = (
            f"Sure thing, {customer_name}! 📝\n\n"
            f"To update your profile details:\n"
            f"1. Log in to your account\n"
            f"2. Go to **Settings** → **Profile**\n"
            f"3. Update your address, phone, or email\n"
            f"4. Click **Save Changes**\n\n"
            f"Please note: changes won't affect orders that are already shipped. "
            f"Need help with a specific change? Let me know! 😊"
        )
    else:
        state["agent_response"] = (
            f"I'd be happy to help with your account, {customer_name}! 🙂\n\n"
            f"Could you tell me a bit more about what you need? For example:\n"
            f"• Password reset\n"
            f"• Update address or phone number\n"
            f"• Account access issues\n"
            f"• Delete account\n\n"
            f"Or I can connect you with our account specialists if you'd prefer. Just let me know! 💬"
        )

    state["action_taken"] = "account_help"
    return state


def generate_response(state: AgentState) -> AgentState:
    """
    Node: Final response formatting.
    If agent_response is already set by a handler, just pass through.
    Otherwise, generate a response using Gemini.
    """
    if state.get("agent_response"):
        return state

    # Fallback: generate response with Gemini using any available context
    try:
        model = genai.GenerativeModel(settings.GEMINI_MODEL)
        context = state.get("retrieved_context", [])
        context_text = "\n".join(context) if context else "No specific context available."

        prompt = (
            f"You are a friendly e-commerce customer support agent called SmartBot. "
            f"The customer ({state.get('customer_name', 'Customer')}) sent: '{state['message']}'\n"
            f"Intent: {state.get('intent', 'unknown')}\n"
            f"Context: {context_text}\n\n"
            f"Provide a helpful, warm response. Use 1-2 emojis. Keep it concise."
        )

        response = model.generate_content(prompt)
        state["agent_response"] = response.text.strip()
        state["action_taken"] = state.get("action_taken", "gemini_fallback")

    except Exception as e:
        state["agent_response"] = (
            "I'm not entirely sure about that, but I'd love to help! "
            "Could you provide a bit more detail about what you need? 🤔"
        )
        state["error"] = str(e)

    return state


def check_escalation(state: AgentState) -> str:
    """Conditional edge: check if escalation is needed after agent handling."""
    if state.get("needs_escalation"):
        return "handle_escalation"
    return "generate_response"


def route_to_agent(state: AgentState) -> str:
    """Conditional edge: route to the appropriate agent based on intent."""
    intent = state.get("intent", "unknown")

    # If already flagged for escalation (e.g., by sentiment analysis)
    if state.get("needs_escalation"):
        return "handle_escalation"

    # Check if this is an external order tracking request
    if intent == "order_status" and state.get("entities", {}).get("courier") and state.get("entities", {}).get("external_tracking_id"):
        return "handle_external_tracking"

    routing = {
        "order_status": "handle_order_status",
        "refund_return": "handle_refund",
        "product_question": "handle_product_qa",
        "account_issue": "handle_account",
        "complaint": "handle_escalation",  # Complaints go directly to escalation
        "greeting": "handle_greeting",
        "thanks": "handle_thanks",
        "unknown": "handle_product_qa",  # Fallback: try RAG to find an answer
    }

    return routing.get(intent, "handle_product_qa")


# ─── Build the Graph ──────────────────────────────────────────────

def build_agent_graph():
    """Build and compile the LangGraph agent pipeline."""
    graph = StateGraph(AgentState)

    # Add nodes
    graph.add_node("classify_intent", classify_intent)
    graph.add_node("analyze_sentiment", analyze_sentiment_node)
    graph.add_node("handle_order_status", handle_order_status)
    graph.add_node("handle_external_tracking", handle_external_tracking)
    graph.add_node("handle_refund", handle_refund)
    graph.add_node("handle_product_qa", handle_product_qa)
    graph.add_node("handle_account", handle_account)
    graph.add_node("handle_escalation", handle_escalation)
    graph.add_node("handle_greeting", handle_greeting)
    graph.add_node("handle_thanks", handle_thanks)
    graph.add_node("generate_response", generate_response)

    # Set entry point
    graph.set_entry_point("classify_intent")

    # classify_intent → analyze_sentiment
    graph.add_edge("classify_intent", "analyze_sentiment")

    # analyze_sentiment → route_to_agent (conditional)
    graph.add_conditional_edges(
        "analyze_sentiment",
        route_to_agent,
        {
            "handle_order_status": "handle_order_status",
            "handle_external_tracking": "handle_external_tracking",
            "handle_refund": "handle_refund",
            "handle_product_qa": "handle_product_qa",
            "handle_account": "handle_account",
            "handle_escalation": "handle_escalation",
            "handle_greeting": "handle_greeting",
            "handle_thanks": "handle_thanks",
        },
    )

    # Agent nodes → check_escalation (conditional)
    for node in ["handle_order_status", "handle_external_tracking", "handle_refund", "handle_product_qa", "handle_account"]:
        graph.add_conditional_edges(
            node,
            check_escalation,
            {
                "handle_escalation": "handle_escalation",
                "generate_response": "generate_response",
            },
        )

    # Direct-to-end nodes
    graph.add_edge("handle_greeting", END)
    graph.add_edge("handle_thanks", END)
    graph.add_edge("handle_escalation", END)
    graph.add_edge("generate_response", END)

    return graph.compile()


# Compiled graph (singleton)
_agent_graph = None


def get_agent_graph():
    """Get or create the compiled agent graph."""
    global _agent_graph
    if _agent_graph is None:
        _agent_graph = build_agent_graph()
    return _agent_graph


async def run_agent(
    customer_id: str,
    conversation_id: str,
    message: str,
    chat_history: list[dict],
) -> dict:
    """
    Convenience function to run the agent graph.

    Args:
        customer_id: The customer's ID
        conversation_id: The conversation ID
        message: The customer's current message
        chat_history: Previous messages in the conversation

    Returns:
        dict with agent_response, intent, sentiment, action_taken, etc.
    """
    start_time = time.time()

    # Look up customer name
    customer_name = ""
    db = SessionLocal()
    try:
        customer = db.query(Customer).filter(Customer.id == customer_id).first()
        if customer:
            customer_name = customer.name.split()[0]  # First name
    finally:
        db.close()

    # Build initial state
    initial_state: AgentState = {
        "customer_id": customer_id,
        "customer_name": customer_name,
        "conversation_id": conversation_id,
        "message": message,
        "chat_history": chat_history,
        "intent": "",
        "entities": {},
        "sentiment": "neutral",
        "sentiment_score": 0.0,
        "agent_response": "",
        "action_taken": "",
        "needs_escalation": False,
        "escalation_reason": "",
        "retrieved_context": [],
        "tools_used": [],
        "error": "",
    }

    # Run the graph
    graph = get_agent_graph()
    result = graph.invoke(initial_state)

    elapsed = round(time.time() - start_time, 2)

    return {
        "response": result.get("agent_response", "I'm sorry, I couldn't process that. Let me connect you with a human agent."),
        "intent": result.get("intent", "unknown"),
        "sentiment": result.get("sentiment", "neutral"),
        "sentiment_score": result.get("sentiment_score", 0.0),
        "action_taken": result.get("action_taken", ""),
        "tools_used": result.get("tools_used", []),
        "needs_escalation": result.get("needs_escalation", False),
        "error": result.get("error", ""),
        "processing_time": elapsed,
    }
