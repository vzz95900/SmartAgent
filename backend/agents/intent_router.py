"""
Intent Router — Classifies customer intent and extracts entities.
Uses Gemini LLM for intent classification + spaCy/regex for entity extraction.
"""

import re
import json
import google.generativeai as genai
from backend.config import settings
from backend.agents.state import AgentState

# Configure Gemini
genai.configure(api_key=settings.GEMINI_API_KEY)

# Valid intents
VALID_INTENTS = [
    "order_status",
    "refund_return",
    "product_question",
    "account_issue",
    "complaint",
    "greeting",
    "thanks",
    "unknown",
]

INTENT_CLASSIFICATION_PROMPT = """You are an intent classifier for an e-commerce customer support system.

Given the customer's message and conversation history, classify the PRIMARY intent into exactly one of these categories:

- order_status: Customer wants to track, check status, or know about their order delivery
- refund_return: Customer wants to return a product, get a refund, or exchange an item
- product_question: Customer is asking about a product's features, price, availability, or recommendations
- account_issue: Customer has account-related issues (password, address, phone number update)
- complaint: Customer is expressing dissatisfaction, frustration, or lodging a complaint
- greeting: Customer is just saying hello, hi, or starting a conversation
- thanks: Customer is thanking or expressing gratitude
- unknown: Intent cannot be determined or doesn't fit any category

IMPORTANT RULES:
1. If the customer mentions "return", "refund", "exchange", or "money back" → refund_return
2. If the customer mentions "track", "where is", "order status", "delivery", "shipped" → order_status
3. If angry AND also asking about an order → classify as the action intent (order_status/refund_return), NOT complaint
4. Only use "complaint" when the customer is PURELY expressing frustration without a specific action request
5. Consider the full conversation history for context

Conversation History:
{chat_history}

Current Customer Message: {message}

Respond with ONLY a JSON object in this exact format:
{{"intent": "one_of_the_intents_above", "confidence": 0.0_to_1.0, "reasoning": "brief explanation"}}
"""


def classify_intent(state: AgentState) -> AgentState:
    """
    LangGraph node: Classify the customer's intent and extract entities.
    """
    try:
        message = state["message"]
        chat_history = state.get("chat_history", [])

        # Format chat history for prompt
        history_text = ""
        if chat_history:
            for msg in chat_history[-6:]:  # Last 6 messages for context
                role = msg.get("role", "unknown")
                content = msg.get("content", "")
                history_text += f"{role}: {content}\n"
        else:
            history_text = "(No previous conversation)"

        # Call Gemini for intent classification
        model = genai.GenerativeModel(settings.GEMINI_MODEL)
        prompt = INTENT_CLASSIFICATION_PROMPT.format(
            chat_history=history_text,
            message=message,
        )

        response = model.generate_content(prompt)
        response_text = response.text.strip()

        # Parse JSON response
        # Clean up markdown code blocks if present
        if "```" in response_text:
            response_text = re.sub(r"```json?\s*", "", response_text)
            response_text = re.sub(r"```\s*", "", response_text)

        result = json.loads(response_text)
        intent = result.get("intent", "unknown")

        # Validate intent
        if intent not in VALID_INTENTS:
            intent = "unknown"

        # Extract entities
        entities = extract_entities(message)

        state["intent"] = intent
        state["entities"] = entities
        state["tools_used"] = state.get("tools_used", []) + ["gemini_intent_classification", "entity_extraction"]

    except Exception as e:
        # Fallback: try simple keyword-based classification
        state["intent"] = _keyword_fallback(state["message"])
        state["entities"] = extract_entities(state["message"])
        state["error"] = f"Intent classification error: {str(e)}"
        state["tools_used"] = state.get("tools_used", []) + ["keyword_fallback"]

    return state


def extract_entities(text: str) -> dict:
    """
    Extract entities from the customer message using regex patterns.
    Falls back to regex-only if spaCy is not available.
    """
    entities = {}

    # Extract order numbers (ORD-XXXX pattern)
    order_matches = re.findall(r"ORD-\d+", text, re.IGNORECASE)
    if order_matches:
        entities["order_number"] = order_matches[0].upper()

    # Extract tracking numbers (TRK-XX-XXXXX pattern)
    tracking_matches = re.findall(r"TRK-[A-Z]{2}-\d+", text, re.IGNORECASE)
    if tracking_matches:
        entities["tracking_number"] = tracking_matches[0].upper()

    # Extract amounts (₹XXX or $XXX or XXX rupees)
    amount_matches = re.findall(r"[₹$]\s*[\d,]+\.?\d*|\d[\d,]*\.?\d*\s*(?:rupees?|dollars?|rs\.?|inr|usd)", text, re.IGNORECASE)
    if amount_matches:
        # Clean and parse the first amount found
        amount_str = re.sub(r"[₹$,\s]|rupees?|dollars?|rs\.?|inr|usd", "", amount_matches[0], flags=re.IGNORECASE)
        try:
            entities["amount"] = float(amount_str)
        except ValueError:
            pass

    # Extract product-related keywords
    # Common product names from our catalog
    product_keywords = [
        "headphones", "headphone", "earbuds", "earphone", "airpods",
        "smartwatch", "watch", "power bank", "powerbank", "tablet",
        "t-shirt", "tshirt", "jacket", "jeans", "hoodie",
        "shoes", "sneakers", "running shoes", "backpack",
        "water bottle", "bottle", "desk lamp", "lamp",
        "cushion", "sunglasses",
    ]

    text_lower = text.lower()
    found_products = [kw for kw in product_keywords if kw in text_lower]
    if found_products:
        entities["product_keywords"] = found_products

    # Extract brand names
    brand_keywords = [
        "sony", "apple", "boat", "ambrane", "samsung",
        "nike", "adidas", "puma", "levi", "levis", "woodland",
        "wildcraft", "milton", "philips", "noise", "campus",
        "ray-ban", "rayban",
    ]
    found_brands = [brand for brand in brand_keywords if brand in text_lower]
    if found_brands:
        entities["brands"] = found_brands

    # Extract courier names
    couriers = ["bluedart", "delhivery", "dtdc", "xpressbees", "ecom express", "amazon", "flipkart", "myntra", "meesho"]
    text_lower = text.lower()
    found_couriers = [c for c in couriers if c in text_lower]
    if found_couriers:
        entities["courier"] = found_couriers[0]
        
        # If a courier is found, try to find a generic alphanumeric tracking number
        # Look for a string of at least 8 alphanumeric characters
        generic_tracking = re.findall(r"\b[A-Z0-9]{8,20}\b", text, re.IGNORECASE)
        if generic_tracking:
            # Filter out things that are already identified as something else
            for track_id in generic_tracking:
                if not track_id.upper().startswith("ORD-") and not track_id.upper().startswith("TRK-"):
                    entities["external_tracking_id"] = track_id.upper()
                    break

    # Try spaCy for additional NER
    try:
        import spacy
        nlp = spacy.load("en_core_web_sm")
        doc = nlp(text)
        spacy_entities = {}
        for ent in doc.ents:
            if ent.label_ in ("DATE", "TIME", "MONEY", "PERSON", "ORG"):
                key = ent.label_.lower()
                if key not in spacy_entities:
                    spacy_entities[key] = []
                spacy_entities[key].append(ent.text)
        if spacy_entities:
            entities["spacy"] = spacy_entities
    except (ImportError, OSError):
        pass  # spaCy not available, continue with regex-only

    return entities


def _keyword_fallback(message: str) -> str:
    """Simple keyword-based intent classification as fallback."""
    text = message.lower()

    if any(w in text for w in ["track", "where is", "order status", "delivery", "shipped", "tracking", "when will"]):
        return "order_status"
    elif any(w in text for w in ["return", "refund", "money back", "exchange", "cancel"]):
        return "refund_return"
    elif any(w in text for w in ["product", "price", "available", "stock", "recommend", "compare", "features", "specs", "good for"]):
        return "product_question"
    elif any(w in text for w in ["account", "password", "email", "phone", "address", "login", "profile"]):
        return "account_issue"
    elif any(w in text for w in ["terrible", "worst", "horrible", "angry", "frustrated", "complaint", "unacceptable"]):
        return "complaint"
    elif any(w in text for w in ["hi", "hello", "hey", "good morning", "good evening"]):
        return "greeting"
    elif any(w in text for w in ["thank", "thanks", "appreciate"]):
        return "thanks"
    else:
        return "unknown"
