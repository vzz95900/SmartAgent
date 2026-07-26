"""
Agent State definition for the LangGraph pipeline.
Defines the TypedDict that flows through all agent nodes.
"""

from typing import TypedDict


class AgentState(TypedDict):
    """State that flows through the LangGraph agent pipeline."""

    # Customer context
    customer_id: str
    customer_name: str
    conversation_id: str

    # Current message
    message: str                    # Current customer message
    chat_history: list[dict]        # Full conversation history [{role, content}, ...]

    # Classification
    intent: str                     # Classified intent
    entities: dict                  # Extracted entities (order_id, product_name, etc.)

    # Sentiment
    sentiment: str                  # positive, neutral, negative, angry
    sentiment_score: float          # -1.0 to 1.0

    # Agent output
    agent_response: str             # Final response to send to customer
    action_taken: str               # What action was performed (for logging)

    # Escalation
    needs_escalation: bool          # Whether to escalate to human
    escalation_reason: str          # Why escalation is needed

    # RAG
    retrieved_context: list[str]    # RAG results from knowledge base

    # Tracking
    tools_used: list[str]           # Track which tools/APIs were called
    error: str                      # Error message if any node fails
