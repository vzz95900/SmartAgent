"""
Sentiment Analysis utility.
Uses HuggingFace DistilBERT for ML-based sentiment + rule-based anger detection.
"""

import re
from transformers import pipeline

# Lazy-loaded sentiment pipeline
_sentiment_pipeline = None

# Anger signal keywords
ANGER_KEYWORDS = [
    "legal", "lawsuit", "lawyer", "court", "sue",
    "worst", "terrible", "horrible", "disgusting", "pathetic",
    "scam", "fraud", "cheat", "steal", "robbery",
    "complaint", "consumer forum", "consumer court",
    "unacceptable", "ridiculous", "outrageous", "furious",
    "never again", "worst experience", "waste of money",
]


def _get_pipeline():
    """Lazy-load the sentiment analysis pipeline."""
    global _sentiment_pipeline
    if _sentiment_pipeline is None:
        print("  ⏳ Loading sentiment analysis model...")
        _sentiment_pipeline = pipeline(
            "sentiment-analysis",
            model="distilbert-base-uncased-finetuned-sst-2-english",
            device=-1,  # CPU
        )
        print("  ✓ Sentiment model loaded")
    return _sentiment_pipeline


def analyze_sentiment(text: str, message_count_in_conversation: int = 0) -> dict:
    """
    Analyze sentiment of a text message.

    Returns:
        dict with keys:
        - sentiment: str — "positive", "neutral", "negative", "angry"
        - score: float — -1.0 to 1.0 (negative to positive)
        - needs_escalation: bool — True if anger detected and message count >= 2
        - anger_signals: list[str] — detected anger indicators
    """
    try:
        pipe = _get_pipeline()
        result = pipe(text[:512])[0]  # Truncate to model's max length

        # DistilBERT outputs POSITIVE/NEGATIVE with confidence
        label = result["label"]  # "POSITIVE" or "NEGATIVE"
        confidence = result["score"]  # 0.0 to 1.0

        # Convert to -1.0 to 1.0 scale
        if label == "POSITIVE":
            score = confidence  # 0.5 to 1.0
        else:
            score = -confidence  # -1.0 to -0.5

        # Rule-based anger detection
        anger_signals = _detect_anger_signals(text)

        # Determine sentiment category
        if anger_signals:
            sentiment = "angry"
            # Adjust score more negative if anger signals found
            score = min(score, -0.6)
        elif score > 0.6:
            sentiment = "positive"
        elif score > 0.0:
            sentiment = "neutral"
        elif score > -0.5:
            sentiment = "negative"
        else:
            sentiment = "angry"

        # Escalation logic: angry after 2+ messages in conversation
        needs_escalation = (
            sentiment == "angry" and message_count_in_conversation >= 2
        )

        return {
            "sentiment": sentiment,
            "score": round(score, 3),
            "needs_escalation": needs_escalation,
            "anger_signals": anger_signals,
        }

    except Exception as e:
        # Fallback if model fails
        return {
            "sentiment": "neutral",
            "score": 0.0,
            "needs_escalation": False,
            "anger_signals": [],
            "error": str(e),
        }


def _detect_anger_signals(text: str) -> list[str]:
    """
    Rule-based anger signal detection.
    Catches things the ML model might miss: ALL CAPS, excessive punctuation, threat words.
    """
    signals = []

    # Check for ALL CAPS (more than 50% of words are uppercase and text is long enough)
    words = text.split()
    if len(words) >= 3:
        caps_ratio = sum(1 for w in words if w.isupper() and len(w) > 1) / len(words)
        if caps_ratio > 0.5:
            signals.append("ALL_CAPS")

    # Check for excessive exclamation marks
    exclamation_count = text.count("!")
    if exclamation_count >= 3:
        signals.append("EXCESSIVE_EXCLAMATION")

    # Check for anger keywords
    text_lower = text.lower()
    found_keywords = [kw for kw in ANGER_KEYWORDS if kw in text_lower]
    if found_keywords:
        signals.extend([f"KEYWORD:{kw}" for kw in found_keywords[:3]])  # Limit to 3

    # Check for repeated characters (frustration indicator)
    if re.search(r"(.)\1{4,}", text):
        signals.append("REPEATED_CHARS")

    return signals
