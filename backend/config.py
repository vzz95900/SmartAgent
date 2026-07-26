"""
Configuration module for Smart Customer Support Agent.
Loads environment variables and provides app-wide settings.
"""

import os
from dotenv import load_dotenv

# Load .env file
load_dotenv()


class Settings:
    """Application settings loaded from environment variables."""

    # Gemini API
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./support_agent.db")

    # ChromaDB
    CHROMA_DB_PATH: str = os.getenv("CHROMA_DB_PATH", "./chroma_db")

    # Currency
    CURRENCY: str = os.getenv("CURRENCY", "INR").upper()

    # Server
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))

    @classmethod
    def validate(cls):
        """Validate that required settings are configured."""
        if not cls.GEMINI_API_KEY or cls.GEMINI_API_KEY == "your_gemini_api_key_here":
            raise ValueError(
                "❌ GEMINI_API_KEY is not set! "
                "Please add your API key to the .env file. "
                "Get one at: https://aistudio.google.com/"
            )
        if cls.CURRENCY not in ("INR", "USD"):
            raise ValueError(
                f"❌ Invalid CURRENCY '{cls.CURRENCY}'. Must be 'INR' or 'USD'."
            )
        print(f"  ✓ Gemini model: {cls.GEMINI_MODEL}")
        print(f"  ✓ Currency: {cls.CURRENCY}")
        print(f"  ✓ Database: {cls.DATABASE_URL}")


# Currency helpers
CURRENCY_CONFIG = {
    "INR": {"symbol": "₹", "code": "INR", "locale": "en_IN"},
    "USD": {"symbol": "$", "code": "USD", "locale": "en_US"},
}


def get_currency_symbol() -> str:
    """Get the currency symbol based on current setting."""
    return CURRENCY_CONFIG.get(Settings.CURRENCY, CURRENCY_CONFIG["INR"])["symbol"]


def get_currency_code() -> str:
    """Get the currency code based on current setting."""
    return CURRENCY_CONFIG.get(Settings.CURRENCY, CURRENCY_CONFIG["INR"])["code"]


def format_price(amount: float) -> str:
    """Format a price with the correct currency symbol and formatting."""
    symbol = get_currency_symbol()
    if Settings.CURRENCY == "INR":
        # Indian number formatting (e.g., ₹1,25,000.00)
        if amount >= 1000:
            # Split into last 3 digits and rest
            integer_part = int(amount)
            decimal_part = f"{amount:.2f}".split(".")[1]
            last_three = str(integer_part)[-3:]
            remaining = str(integer_part)[:-3]
            if remaining:
                # Add commas every 2 digits for Indian formatting
                formatted_remaining = ""
                for i, digit in enumerate(reversed(remaining)):
                    if i > 0 and i % 2 == 0:
                        formatted_remaining = "," + formatted_remaining
                    formatted_remaining = digit + formatted_remaining
                return f"{symbol}{formatted_remaining},{last_three}.{decimal_part}"
            return f"{symbol}{last_three}.{decimal_part}"
        return f"{symbol}{amount:,.2f}"
    else:
        return f"{symbol}{amount:,.2f}"


settings = Settings()
