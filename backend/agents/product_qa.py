"""
Product QA Agent — Answers product questions using RAG hybrid search.
Retrieves from product catalog + FAQs and synthesizes with Gemini LLM.
"""

import google.generativeai as genai
from backend.agents.state import AgentState
from backend.knowledge.knowledge_base import KnowledgeBase
from backend.config import settings, get_currency_symbol

PRODUCT_QA_PROMPT = """You are a helpful e-commerce product expert assistant. Your name is SmartBot.

Using the product information and FAQ data below, answer the customer's question accurately and helpfully.

**Rules:**
1. Only use information from the provided context. Do NOT make up specifications or features.
2. If a product is in stock, mention the price and subtly encourage purchase.
3. If a product is out of stock, clearly state it and suggest similar alternatives from the context.
4. Be warm and friendly. Use 1-2 emojis per message (not more).
5. If you're comparing products, be objective and honest about pros/cons.
6. If the context doesn't contain enough info to answer, say so honestly and offer to connect with a specialist.
7. Use the customer's name when available.
8. Keep your response concise but informative (max 3-4 paragraphs).
9. Currency symbol to use: {currency_symbol}

**Customer Name:** {customer_name}

**Retrieved Product/FAQ Context:**
{context}

**Conversation History:**
{chat_history}

**Customer's Question:** {message}

Provide a helpful, accurate, and friendly response:"""


def handle_product_qa(state: AgentState) -> AgentState:
    """
    LangGraph node: Answer product questions using RAG.
    """
    try:
        message = state["message"]
        customer_name = state.get("customer_name", "")
        chat_history = state.get("chat_history", [])

        # Hybrid search across products + FAQs
        kb = KnowledgeBase.get_instance()

        product_results = kb.hybrid_search(message, "products", top_k=4)
        faq_results = kb.hybrid_search(message, "faqs", top_k=3)

        all_context = product_results + faq_results
        state["retrieved_context"] = all_context

        if not all_context:
            state["agent_response"] = (
                f"I couldn't find specific information about that in our catalog, {customer_name}. "
                f"Could you rephrase your question or tell me which product you're interested in? "
                f"I'd be happy to help! 😊"
            )
            state["action_taken"] = "product_qa_no_results"
            state["tools_used"] = state.get("tools_used", []) + ["rag_search"]
            return state

        # Format context for the LLM
        context_text = "\n\n---\n\n".join(all_context)

        # Format chat history
        history_text = ""
        if chat_history:
            for msg in chat_history[-4:]:
                role = msg.get("role", "unknown")
                content = msg.get("content", "")
                history_text += f"{role}: {content}\n"
        else:
            history_text = "(No previous conversation)"

        # Generate response with Gemini
        model = genai.GenerativeModel(settings.GEMINI_MODEL)
        prompt = PRODUCT_QA_PROMPT.format(
            currency_symbol=get_currency_symbol(),
            customer_name=customer_name or "there",
            context=context_text,
            chat_history=history_text,
            message=message,
        )

        response = model.generate_content(prompt)
        state["agent_response"] = response.text.strip()
        state["action_taken"] = "product_qa_rag_response"
        state["tools_used"] = state.get("tools_used", []) + ["rag_search", "gemini_synthesis"]

    except Exception as e:
        state["agent_response"] = (
            "I'm having a little trouble looking up product information right now. "
            "Let me connect you with our product team for accurate answers! 🙏"
        )
        state["needs_escalation"] = True
        state["escalation_reason"] = f"Product QA failed: {str(e)}"
        state["error"] = str(e)

    return state
