"""
In-memory dataset for credit card verification.

This is intentionally simple and easy to replace with a real database
or external service in the future.
"""

from typing import Dict, Any


# Example dataset: mapping from card_number -> metadata
# In a real-world application, this would be stored in a secure database.
CARD_DATASET: Dict[str, Dict[str, Any]] = {
    # HDFC Bank sample cards
    "4111111111111111": {
        "bank_name": "HDFC Bank",
        "card_holder_name": "Rahul Sharma",
        "card_type": "VISA",
        "country": "IN",
    },
    "4111111111111112": {
        "bank_name": "HDFC Bank",
        "card_holder_name": "Rohit Verma",
        "card_type": "VISA",
        "country": "IN",
    },
    # ICICI Bank sample cards
    "5105105105105100": {
        "bank_name": "ICICI Bank",
        "card_holder_name": "Ananya Singh",
        "card_type": "MASTERCARD",
        "country": "IN",
    },
    "5105105105105101": {
        "bank_name": "ICICI Bank",
        "card_holder_name": "Sandeep Kumar",
        "card_type": "MASTERCARD",
        "country": "IN",
    },
    # SBI sample cards
    "5200828282828210": {
        "bank_name": "SBI",
        "card_holder_name": "Priya Gupta",
        "card_type": "MASTERCARD",
        "country": "IN",
    },
    "5200828282828211": {
        "bank_name": "SBI",
        "card_holder_name": "Vikram Malhotra",
        "card_type": "MASTERCARD",
        "country": "IN",
    },
    # Example Fino Payments Bank card (replace number/name with real test data as needed)
    # NOTE: For security, prefer to use test/sandbox card numbers in real environments.
    "6080020783023813": {
        "bank_name": "Fino Payments Bank",
        "card_holder_name": "Test Cardholder",
        "card_type": "RUPAY",
        "country": "IN",
    },
}


