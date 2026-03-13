"""
Gemini API Integration for Document Data Extraction

This module uses Google's Gemini Vision API to intelligently extract
financial data from documents (PDF or images).

The extracted data is then passed to the existing fuzzy matching system
for verification. This module only improves extraction accuracy and does
not modify the verification logic.
"""

import json
import logging
import os
from typing import Optional, Dict, Any
from io import BytesIO
import base64

# Configure logging first
logger = logging.getLogger("gemini_extraction")

# Try to load .env file if python-dotenv is available
try:
    from dotenv import load_dotenv
    load_dotenv()  # Load environment variables from .env file
except ImportError:
    pass  # python-dotenv not installed, skip .env loading

try:
    import google.generativeai as genai
    from PIL import Image
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
    logger.warning("google-generativeai not installed. Gemini extraction will be disabled.")

# Gemini API key from environment variable (can be set via .env file or system env)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Initialize Gemini client if available
if GEMINI_AVAILABLE and GEMINI_API_KEY:
    try:
        genai.configure(api_key=GEMINI_API_KEY)
        logger.info("Gemini API configured successfully")
    except Exception as e:
        logger.warning(f"Failed to configure Gemini API: {e}")
        GEMINI_AVAILABLE = False


def prepare_image_for_gemini(data: bytes, content_type: str) -> Optional[Image.Image]:
    """
    Convert document bytes to PIL Image for Gemini Vision API.
    
    Args:
        data: File content as bytes
        content_type: MIME type of the file
        
    Returns:
        PIL Image object or None if conversion fails
    """
    try:
        if content_type.startswith("image/"):
            # Direct image
            image = Image.open(BytesIO(data))
            return image
        elif content_type in ("application/pdf", "application/x-pdf"):
            # Convert PDF first page to image
            from pdf2image import convert_from_bytes
            POPPLER_PATH = os.getenv("POPPLER_PATH")
            kwargs = {}
            if POPPLER_PATH:
                kwargs["poppler_path"] = POPPLER_PATH
            images = convert_from_bytes(data, first_page=1, last_page=1, **kwargs)
            if images:
                return images[0]
        return None
    except Exception as e:
        logger.exception("Failed to prepare image for Gemini: %s", e)
        return None


def extract_with_gemini(data: bytes, content_type: str) -> Optional[Dict[str, Any]]:
    """
    Extract financial data from document using Gemini Vision API.
    
    Args:
        data: File content as bytes
        content_type: MIME type of the file
        
    Returns:
        Dictionary with extracted fields or None if extraction fails
    """
    if not GEMINI_AVAILABLE:
        logger.debug("Gemini not available, skipping Gemini extraction")
        return None
    
    if not GEMINI_API_KEY:
        logger.debug("GEMINI_API_KEY not set, skipping Gemini extraction")
        return None
    
    try:
        # Prepare image for Gemini
        image = prepare_image_for_gemini(data, content_type)
        if not image:
            logger.warning("Could not convert document to image for Gemini")
            return None
        
        # Create the prompt
        prompt = """You are a financial document analysis system that works with ANY bank's passbook or statement.

Analyze the uploaded financial document (PDF or image). The document may be a credit card statement or a bank proof document from ANY bank.

Extract the following fields if they are clearly visible:

Credit Card Fields:
- credit_card_number
- cardholder_name
- statement_date

Bank Account Fields (for ANY bank passbook/statement):
- account_number: Look for "Account Number", "A/C No", "Account No", "A/c" labels
- ifsc_code: Look for "IFSC Code", "IFSC", format is 4 letters + 0 + 6 alphanumeric (e.g., HDFC0001234, IDIB000P045, SBIN0001234)
- bank_name: Look for "Bank Name", "Bank:", or bank name on passbook cover (could be any bank name)
- branch_name: Look for "Branch Name", "Branch:", "Branch Address" (could be any branch name)

Important Rules:
* Extract only values that are clearly visible in the document.
* Do not guess or fabricate missing information.
* If a field is not present, return null or empty string.
* For account_number:
  - Prefer numbers next to labels like "Account Number", "A/C No", "Account No", "A/c".
  - NEVER use "Customer ID", "Customer Number", "MICR Code", or "PIN Code" as account_number.
  - Prefer longer numbers (10+ digits) over shorter ones when both are candidates.
  - Remove spaces or dashes and return only digits.
* For ifsc_code:
  - Look for the standard IFSC pattern (4 letters + 0 + 6 alphanumeric) and return in uppercase.
* Return bank names exactly as written in the document (preserve original capitalization and formatting).
* Return branch names exactly as written in the document (you may remove a trailing word "BRANCH").
* Work with ANY bank's format - do not assume specific bank names or layouts.
* Return the result strictly in JSON format.

Output format:
{
"document_type": "credit_card | bank_proof | unknown",
"credit_card_number": "",
"cardholder_name": "",
"statement_date": "",
"account_number": "",
"ifsc_code": "",
"bank_name": "",
"branch_name": ""
}"""

        # Call Gemini Vision API
        model = genai.GenerativeModel('gemini-1.5-flash')
        response = model.generate_content([prompt, image])
        
        # Extract JSON from response
        response_text = response.text.strip()
        
        # Try to find JSON in the response (in case there's extra text)
        json_start = response_text.find('{')
        json_end = response_text.rfind('}') + 1
        
        if json_start >= 0 and json_end > json_start:
            json_str = response_text[json_start:json_end]
            extracted_data = json.loads(json_str)
            
            logger.info("Gemini extraction successful: %s", extracted_data.get("document_type", "unknown"))
            return extracted_data
        else:
            logger.warning("No valid JSON found in Gemini response: %s", response_text[:200])
            return None
            
    except json.JSONDecodeError as e:
        logger.exception("Failed to parse Gemini JSON response: %s", e)
        return None
    except Exception as e:
        logger.exception("Gemini extraction failed: %s", e)
        return None


def normalize_gemini_extracted_data(gemini_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalize Gemini-extracted data to match expected formats.
    
    Args:
        gemini_data: Raw data from Gemini API
        
    Returns:
        Normalized dictionary with cleaned values
    """
    normalized = {
        "document_type": gemini_data.get("document_type", "unknown"),
        "credit_card_number": None,
        "cardholder_name": None,
        "statement_date": None,
        "account_number": None,
        "ifsc_code": None,
        "bank_name": None,
        "branch_name": None,
    }
    
    # Normalize credit card number (remove spaces/dashes)
    cc_num = gemini_data.get("credit_card_number", "")
    if cc_num:
        normalized["credit_card_number"] = "".join(filter(str.isdigit, str(cc_num)))
    
    # Normalize account number (remove spaces/dashes)
    acc_num = gemini_data.get("account_number", "")
    if acc_num:
        normalized["account_number"] = "".join(filter(str.isdigit, str(acc_num)))
    
    # Normalize IFSC code (uppercase, remove spaces)
    ifsc = gemini_data.get("ifsc_code", "")
    if ifsc:
        normalized["ifsc_code"] = str(ifsc).replace(" ", "").upper()
    
    # Keep other fields as-is (but convert None/empty to None)
    normalized["cardholder_name"] = gemini_data.get("cardholder_name") or None
    normalized["statement_date"] = gemini_data.get("statement_date") or None
    normalized["bank_name"] = gemini_data.get("bank_name") or None
    normalized["branch_name"] = gemini_data.get("branch_name") or None
    
    return normalized

