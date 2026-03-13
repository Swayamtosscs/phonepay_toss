"""
Bank Proof Verification Module

This module provides functionality to verify bank proof documents (PDF or image)
by comparing extracted document data with user input fields.

This is a completely separate module from the existing credit card fuzzy matching system.
"""

import re
import logging
from typing import Optional, Dict, Any, List, Tuple
from io import BytesIO

import pdfplumber
from pdf2image import convert_from_bytes
import pytesseract
from rapidfuzz import fuzz
import os
from PIL import Image

# Configure logging first
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
)
logger = logging.getLogger("bank_proof_verification")

# Import Gemini extraction module (after logger is configured)
try:
    from gemini_extraction import extract_with_gemini, normalize_gemini_extracted_data
    GEMINI_EXTRACTION_AVAILABLE = True
except ImportError:
    GEMINI_EXTRACTION_AVAILABLE = False
    logger.warning("Gemini extraction module not available")

# Optional Poppler path for pdf2image (helps on Windows when PATH differs)
POPPLER_PATH = os.getenv("POPPLER_PATH")


def extract_text_from_document(data: bytes, content_type: str) -> str:
    """
    Extract text from a PDF or image file (in-memory bytes).
    
    For PDFs:
    1. Try normal text extraction with pdfplumber.
    2. If that returns (almost) nothing, fall back to OCR using pdf2image + pytesseract
    
    For images:
    Use OCR directly with pytesseract.
    
    Args:
        data: File content as bytes
        content_type: MIME type of the file
        
    Returns:
        Extracted text as string
    """
    if content_type.startswith("image/"):
        # Direct OCR for images
        logger.info("Extracting text from image using OCR")
        try:
            image = Image.open(BytesIO(data))
            text = pytesseract.image_to_string(image)
            return text or ""
        except Exception as e:
            logger.exception("Failed to extract text from image using OCR: %s", e)
            return ""
    
    elif content_type in ("application/pdf", "application/x-pdf"):
        # PDF extraction
        try:
            with BytesIO(data) as buffer:
                with pdfplumber.open(buffer) as pdf:
                    texts = []
                    for page in pdf.pages:
                        page_text = page.extract_text() or ""
                        texts.append(page_text)
                    text = "\n".join(texts)

                    # If we already have a reasonable amount of text, use it
                    if text and len(text.strip()) > 20:
                        return text
        except Exception as e:
            logger.exception("Failed to extract text from PDF using pdfplumber: %s", e)

        # Fallback: OCR (for scanned/image-only PDFs)
        logger.info("Falling back to OCR for PDF text extraction")
        try:
            kwargs = {}
            if POPPLER_PATH:
                kwargs["poppler_path"] = POPPLER_PATH
            images = convert_from_bytes(data, **kwargs)
            ocr_texts = []
            for img in images:
                ocr_text = pytesseract.image_to_string(img)
                ocr_texts.append(ocr_text or "")
            ocr_result = "\n".join(ocr_texts)
            return ocr_result
        except Exception as e:
            logger.exception("Failed to extract text from PDF using OCR: %s", e)
            return ""
    
    else:
        logger.warning("Unsupported content type: %s", content_type)
        return ""


def normalize_account_number(value: str) -> str:
    """
    Normalize account number by removing all spaces and non-digit characters.
    
    Args:
        value: Account number string
        
    Returns:
        Normalized account number (digits only)
    """
    if not value:
        return ""
    return re.sub(r"\D", "", value or "")


def normalize_ifsc_code(value: str) -> str:
    """
    Normalize IFSC code by converting to uppercase and removing spaces.
    
    Args:
        value: IFSC code string
        
    Returns:
        Normalized IFSC code (uppercase, no spaces)
    """
    if not value:
        return ""
    # Remove spaces, hyphens, and other non-alphanumeric characters (except letters and digits)
    # Then convert to uppercase
    normalized = re.sub(r"[^A-Z0-9]", "", value.strip().upper())
    return normalized


def normalize_bank_branch_name(value: str) -> str:
    """
    Normalize bank or branch name strings for fuzzy matching.
    Works with any bank/branch name format without hardcoded assumptions.
    
    Normalization steps:
    - Remove special characters (keep letters, numbers, spaces)
    - Convert to lowercase
    - Collapse multiple spaces
    - Remove common suffixes like "BRANCH", "LTD", etc. for better matching
    - Trim whitespace
    
    Args:
        value: Bank or branch name string
        
    Returns:
        Normalized name string
    """
    if not value:
        return ""
    
    # Convert to string and strip
    cleaned = str(value).strip()
    
    # Remove common suffixes that might cause mismatches
    # Remove trailing "BRANCH", "BR" (common in passbooks)
    cleaned = re.sub(r"\s+(BRANCH|BR)\s*$", "", cleaned, flags=re.IGNORECASE)
    # Remove trailing "LTD", "LIMITED", "PRIVATE", "NATIONAL"
    cleaned = re.sub(r"\s+(LTD|LIMITED|PRIVATE|NATIONAL|BANK)\s*$", "", cleaned, flags=re.IGNORECASE)
    
    # Keep only alphanumeric characters and spaces (remove special chars)
    cleaned = re.sub(r"[^A-Za-z0-9\s]+", " ", cleaned)
    
    # Collapse multiple spaces and convert to lowercase
    cleaned = re.sub(r"\s+", " ", cleaned).strip().lower()
    
    return cleaned


def find_best_line_match(
    text: str,
    user_input: str,
    min_line_length: int = 3,
) -> Tuple[Optional[str], float]:
    """
    Find the best-matching line in the document text for a given user input
    using fuzzy matching.

    Args:
        text: Full extracted document text
        user_input: User-provided value to match
        min_line_length: Minimum length for a line to be considered

    Returns:
        (best_line, best_score)
    """
    if not text or not user_input:
        return None, 0.0

    best_score = 0.0
    best_line: Optional[str] = None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if len(line) < min_line_length:
            continue

        score = fuzzy_match_strings(line, user_input)
        if score > best_score:
            best_score = score
            best_line = line

    return best_line, best_score


def extract_account_number(text: str) -> Optional[str]:
    """
    Extract account number from document text using generic patterns.
    Works for any passbook format without hardcoded assumptions.

    Strategy:
    1. Line-based search: find lines containing account-related labels and
       pick the longest digit sequence on the same or next line.
    2. Regex-based search on the whole text for labeled patterns.
    3. Fallback: look for standalone long digit sequences, while excluding
       Customer ID, MICR, PIN codes, etc.

    Args:
        text: Document text

    Returns:
        Extracted account number or None
    """
    if not text:
        return None

    # 1) Line-based search around "account" labels (handles label/value on next line)
    lines = text.splitlines()
    line_candidates: list[tuple[str, int]] = []

    for i, raw_line in enumerate(lines):
        lower_line = raw_line.lower()
        if "account" in lower_line and "customer" not in lower_line:
            # Collect this line + a small window of following lines
            window_text = raw_line
            if i + 1 < len(lines):
                window_text += " " + lines[i + 1]
            if i + 2 < len(lines):
                window_text += " " + lines[i + 2]

            for match in re.finditer(r"(\d[\d\s-]{6,25})", window_text):
                candidate = normalize_account_number(match.group(1))
                if 8 <= len(candidate) <= 18:
                    # Weight by length; line-based hits are strong candidates
                    weight = len(candidate)
                    if len(candidate) >= 10:
                        weight += 10
                    line_candidates.append((candidate, weight))

    if line_candidates:
        return max(line_candidates, key=lambda x: x[1])[0]

    # 2) Regex-based labeled patterns across full text
    labeled_patterns = [
        r"(?:account\s*(?:number|no|num)?\s*:?\s*)([0-9][0-9\s-]{7,25})",
        r"(?:a/c\s*(?:no|number|num)?\s*:?\s*)([0-9][0-9\s-]{7,25})",
        r"(?:a\.?c\.?\s*(?:no|number|num)?\s*:?\s*)([0-9][0-9\s-]{7,25})",
        r"(?:account\s*:?\s*)([0-9][0-9\s-]{7,25})",
    ]

    labeled_candidates: list[tuple[str, int]] = []
    for pattern in labeled_patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            account_num = normalize_account_number(match.group(1))
            if 8 <= len(account_num) <= 18:
                labeled_candidates.append((account_num, len(account_num)))

    if labeled_candidates:
        return max(labeled_candidates, key=lambda x: x[1])[0]

    # 3) Fallback: standalone digit sequences with exclusions
    standalone_pattern = r"\b(\d{8,18})\b"
    candidates: list[tuple[str, int]] = []

    # Exclusion patterns for non-account numbers
    exclude_patterns = [
        r"(?:customer\s*(?:id|identification)?|cust\s*id)\s*:?\s*\d+",
        r"\d+\s*(?:customer\s*(?:id|identification)?|cust\s*id)",
        r"(?:micr\s*(?:code)?)\s*:?\s*\d+",
        r"\d+\s*(?:micr\s*(?:code)?)",
        r"(?:pin\s*(?:code)?)\s*:?\s*\d+",
        r"\d+\s*(?:pin\s*(?:code)?)",
    ]
    exclude_positions: list[tuple[int, int]] = []
    for pattern in exclude_patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            exclude_positions.append((match.start(), match.end()))

    for match in re.finditer(standalone_pattern, text):
        num_start, num_end = match.span()
        num = normalize_account_number(match.group(1))

        # Skip if this number is near an exclusion pattern
        skip = False
        for excl_start, excl_end in exclude_positions:
            if (num_start >= excl_start - 30 and num_start <= excl_end + 30) or \
               (num_end >= excl_start - 30 and num_end <= excl_end + 30):
                skip = True
                break

        if not skip and 8 <= len(num) <= 18:
            weight = len(num)
            if len(num) >= 10:
                weight += 5
            candidates.append((num, weight))

    if candidates:
        return max(candidates, key=lambda x: x[1])[0]

    return None


def validate_passbook_fields(
    document_data: bytes,
    content_type: str,
    account_holder_name_input: str,
    account_number_input: str,
    ifsc_input: str,
    bank_name_input: str,
) -> Dict[str, Any]:
    """
    Generic validation for any bank passbook PDF/image.

    For each user-provided field, searches the extracted text and computes
    a fuzzy similarity score against the best candidate found in the document.

    Returns a per-field result with:
      - extracted_value
      - similarity_score (0–100)
      - status: "Matched" / "Not Matched"
    """
    logger.info("Starting dynamic passbook validation")

    # 1) Try Gemini first (vision model usually reads text cleaner than OCR)
    gemini_data = None
    if GEMINI_EXTRACTION_AVAILABLE:
        try:
            gemini_raw = extract_with_gemini(document_data, content_type)
            if gemini_raw:
                gemini_data = normalize_gemini_extracted_data(gemini_raw)
                logger.info("Gemini extraction successful for dynamic validation")
        except Exception as e:
            logger.warning("Gemini extraction failed for dynamic validation, falling back to OCR only: %s", e)

    # 2) OCR/text extraction as common text surface for fuzzy line search & regex
    text = extract_text_from_document(document_data, content_type)

    if not text.strip() and not gemini_data:
        logger.warning("No text extracted from document and no Gemini data for dynamic validation")

    # Normalize user inputs
    normalized_input_account = normalize_account_number(account_number_input)
    normalized_input_ifsc = normalize_ifsc_code(ifsc_input)

    results: Dict[str, Any] = {}

    # 1) Account Holder Name (prefer Gemini, then fuzzy on OCR lines)
    holder_extracted: Optional[str] = None
    holder_score: float = 0.0

    if gemini_data and gemini_data.get("cardholder_name"):
        holder_extracted = gemini_data.get("cardholder_name")
        holder_score = fuzzy_match_strings(holder_extracted, account_holder_name_input)
    else:
        holder_extracted_raw, holder_score = find_best_line_match(text, account_holder_name_input)
        holder_extracted = holder_extracted_raw
        if holder_extracted_raw:
            # Remove common prefixes so we compare mostly the name part
            cleaned_holder = re.sub(
                r"(?i)\baccount\s*holder\s*(name)?\s*:?\s*",
                "",
                holder_extracted_raw,
            ).strip()
            if cleaned_holder:
                # Recompute score on cleaned text and keep the better score
                cleaned_score = fuzzy_match_strings(cleaned_holder, account_holder_name_input)
                if cleaned_score > holder_score:
                    holder_score = cleaned_score
                    holder_extracted = cleaned_holder
    holder_status = "Matched" if holder_score >= 85.0 else "Not Matched"
    results["account_holder_name"] = {
        "extracted_value": holder_extracted,
        "similarity_score": float(holder_score),
        "status": holder_status,
    }

    # 2) Account Number (exact / near-exact, prefer Gemini)
    extracted_account = None
    if gemini_data and gemini_data.get("account_number"):
        extracted_account = gemini_data.get("account_number")
    else:
        extracted_account = extract_account_number(text)
    acc_score = 0.0
    if extracted_account and normalized_input_account:
        # Compare normalized digit strings
        acc_score = float(fuzz.ratio(extracted_account, normalized_input_account))
    acc_status = "Matched" if acc_score >= 90.0 else "Not Matched"
    results["account_number"] = {
        "extracted_value": extracted_account,
        "similarity_score": acc_score,
        "status": acc_status,
    }

    # 3) IFSC Code (prefer exact, prefer Gemini)
    extracted_ifsc = None
    if gemini_data and gemini_data.get("ifsc_code"):
        extracted_ifsc = gemini_data.get("ifsc_code")
    else:
        extracted_ifsc = extract_ifsc_code(text)
    if extracted_ifsc and normalized_input_ifsc:
        if extracted_ifsc == normalized_input_ifsc:
            ifsc_score = 100.0
        else:
            ifsc_score = float(fuzz.ratio(extracted_ifsc, normalized_input_ifsc))
    else:
        ifsc_score = 0.0
    ifsc_status = "Matched" if ifsc_score >= 95.0 else "Not Matched"
    results["ifsc_code"] = {
        "extracted_value": extracted_ifsc,
        "similarity_score": ifsc_score,
        "status": ifsc_status,
    }

    # 4) Bank Name (fuzzy, prefer Gemini)
    extracted_bank = None
    if gemini_data and gemini_data.get("bank_name"):
        extracted_bank = gemini_data.get("bank_name")
    else:
        extracted_bank = extract_bank_name(text)
    bank_score = 0.0
    if extracted_bank and bank_name_input:
        bank_score = fuzzy_match_strings(extracted_bank, bank_name_input)
    else:
        # As a fallback, try best line match if extractor failed
        fallback_line, fallback_score = find_best_line_match(text, bank_name_input)
        if fallback_line:
            # Avoid lines that clearly look like IFSC/MICR labels
            lower_line = fallback_line.lower()
            if "ifsc" not in lower_line and "micr" not in lower_line and "code" not in lower_line:
                extracted_bank = fallback_line
                bank_score = fallback_score
    bank_status = "Matched" if bank_score >= 85.0 else "Not Matched"
    results["bank_name"] = {
        "extracted_value": extracted_bank,
        "similarity_score": float(bank_score),
        "status": bank_status,
    }

    return results


def extract_ifsc_code(text: str) -> Optional[str]:
    """
    Extract IFSC code from document text.
    
    IFSC format: 4 letters + 0 + 6 alphanumeric characters (e.g., HDFC0001234, IDIB000P045)
    
    Args:
        text: Document text
        
    Returns:
        Extracted IFSC code or None
    """
    # IFSC pattern: 4 letters, 0, then 6 alphanumeric.
    # Add variants that tolerate spaces inside the code (common in OCR output).
    # Also handle cases where 0 might be followed by letters (e.g., IDIB000P045)
    patterns = [
        # Standard format: 4 letters + 0 + 6 alphanumeric (no spaces)
        r"(?:ifsc\s*(?:code|no|number)?\s*:?\s*)?([A-Z]{4}0[A-Z0-9]{6})",
        # With spaces: 4 letters + space + 0 + space + 6 alphanumeric
        r"(?:ifsc\s*(?:code|no|number)?\s*:?\s*)?([A-Z]{4}\s*0\s*[A-Z0-9]{6})",
        # More flexible: 4 letters + 0 (possibly multiple zeros) + alphanumeric
        r"(?:ifsc\s*(?:code|no|number)?\s*:?\s*)?([A-Z]{4}0+[A-Z0-9]{1,6})",
        # Standalone IFSC pattern (without label, but must be valid format)
        r"\b([A-Z]{4}0[A-Z0-9]{6})\b",
    ]

    for ifsc_pattern in patterns:
        matches = re.finditer(ifsc_pattern, text, re.IGNORECASE)
        for match in matches:
            ifsc = normalize_ifsc_code(match.group(1))
            # Valid IFSC must be exactly 11 characters
            if len(ifsc) == 11:
                # Additional validation: must start with 4 letters, have 0, then 6 alphanumeric
                if re.match(r"^[A-Z]{4}0[A-Z0-9]{6}$", ifsc):
                    return ifsc
    
    return None


def extract_bank_name(text: str) -> Optional[str]:
    """
    Extract bank name from document text using generic patterns.
    Works for any bank passbook without hardcoded bank names.
    
    Looks for patterns like:
    - Bank Name: [Any Bank Name]
    - Bank: [Any Bank Name]
    - [Bank Name] Bank (from passbook covers)
    
    Args:
        text: Document text
        
    Returns:
        Extracted bank name or None
    """
    # Generic patterns to match bank name - no hardcoded bank names
    # Pattern 1: Explicit "Bank Name:" label
    patterns = [
        r"(?:bank\s*(?:name)?\s*:?\s*)([A-Za-z][A-Za-z\s&.,'-]{3,60})",
        # Pattern 2: "Bank:" label
        r"(?:^|\n)\s*(?:bank\s*:?\s*)([A-Za-z][A-Za-z\s&.,'-]{3,60})",
        # Pattern 3: Bank name ending with "Bank" (common in passbook covers)
        r"([A-Z][A-Za-z\s&.,'-]{2,50}\s+bank(?:\s+(?:ltd|limited|private|national|of\s+india))?)",
        # Pattern 4: Bank name at start of document/line (for passbook covers)
        r"^([A-Z][A-Za-z\s&.,'-]{3,40}\s+bank)",
    ]
    
    candidates = []
    for pattern in patterns:
        matches = re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE)
        for match in matches:
            bank_name = match.group(1).strip()
            
            # Skip if it's clearly not a bank name
            if any(skip_word in bank_name.lower() for skip_word in [
                "account", "holder", "number", "customer", "ifsc", "micr", 
                "branch", "address", "date", "balance", "particulars"
            ]):
                continue
            
            # Clean up common suffixes/prefixes
            bank_name = re.sub(r"^(?:bank\s*(?:name)?\s*:?\s*)", "", bank_name, flags=re.IGNORECASE)
            bank_name = bank_name.strip()
            
            # Remove trailing common suffixes but keep the main name
            bank_name = re.sub(r"\s+(ltd|limited|private|national)$", "", bank_name, flags=re.IGNORECASE)
            
            # Remove leading/trailing punctuation
            bank_name = re.sub(r"^[.,\s]+|[.,\s]+$", "", bank_name)
            
            if len(bank_name) >= 3 and len(bank_name) <= 60:
                # Score candidates: labeled ones are better, longer names are better
                score = 100 if "bank name" in match.group(0).lower() or "bank:" in match.group(0).lower() else 50
                score += min(len(bank_name), 30)  # Prefer reasonable length names
                candidates.append((bank_name, score))
    
    if candidates:
        # Return the highest scoring candidate
        return max(candidates, key=lambda x: x[1])[0]
    
    return None


def extract_branch_name(text: str) -> Optional[str]:
    """
    Extract branch name from document text using generic patterns.
    Works for any passbook format without hardcoded assumptions.
    
    Looks for patterns like:
    - Branch Name: [Any Branch Name]
    - Branch: [Any Branch Name]
    - Branch Address: [Any Branch Name]
    
    Args:
        text: Document text
        
    Returns:
        Extracted branch name or None
    """
    # Generic patterns to match branch name - works for any bank
    patterns = [
        r"(?:branch\s*(?:name|address)?\s*:?\s*)([A-Za-z][A-Za-z0-9\s&.,'-]{3,100})",
        r"(?:branch\s*(?:code|no|number)?\s*:?\s*)([A-Za-z][A-Za-z0-9\s&.,'-]{3,100})",
        r"(?:branch\s*:?\s*)([A-Za-z][A-Za-z0-9\s&.,'-]{3,100})",
    ]
    
    candidates = []
    for pattern in patterns:
        matches = re.finditer(pattern, text, re.IGNORECASE)
        for match in matches:
            branch_name = match.group(1).strip()
            
            # Clean up label prefix
            branch_name = re.sub(
                r"^(?:branch\s*(?:name|address|code|no|number)?\s*:?\s*)",
                "",
                branch_name,
                flags=re.IGNORECASE,
            ).strip()

            # Trim anything after obvious separators like "IFSC", "MICR", or numbers that look like codes
            branch_name = re.split(r"\bIFSC\b", branch_name, flags=re.IGNORECASE)[0].strip()
            branch_name = re.split(r"\bMICR\b", branch_name, flags=re.IGNORECASE)[0].strip()
            
            # Remove trailing patterns that look like codes (e.g., PIN codes, branch codes)
            branch_name = re.sub(r"\s+\d{4,8}\s*$", "", branch_name).strip()
            
            # Remove common suffixes (but be careful not to remove valid part of name)
            # Remove trailing "BRANCH" if present (common in passbooks)
            branch_name = re.sub(r"\s+BRANCH\s*$", "", branch_name, flags=re.IGNORECASE).strip()
            # Remove trailing "BR" if it looks like an OCR error for "BRANCH"
            branch_name = re.sub(r"\s+BR\s*$", "", branch_name, flags=re.IGNORECASE).strip()
            
            # Remove trailing punctuation
            branch_name = re.sub(r"[.,\s]+$", "", branch_name).strip()
            
            # Skip if it's too short or looks like a code/number
            if len(branch_name) >= 3 and len(branch_name) <= 100:
                # Skip if it's mostly numbers or looks like a code
                if re.match(r"^[\d\s-]+$", branch_name):
                    continue
                
                # Score candidates: labeled ones are better
                score = 100 if "branch name" in match.group(0).lower() or "branch:" in match.group(0).lower() else 50
                candidates.append((branch_name, score))
    
    if candidates:
        # Return the highest scoring candidate
        return max(candidates, key=lambda x: x[1])[0]
    
    return None


def fuzzy_match_strings(str1: str, str2: str) -> float:
    """
    Perform fuzzy matching between two strings using RapidFuzz.
    
    Args:
        str1: First string
        str2: Second string
        
    Returns:
        Similarity score (0-100)
    """
    if not str1 or not str2:
        return 0.0
    
    normalized1 = normalize_bank_branch_name(str1)
    normalized2 = normalize_bank_branch_name(str2)
    
    if not normalized1 or not normalized2:
        return 0.0
    
    # Use multiple fuzzy matching strategies and take the best score
    scores = []
    
    # Token sort ratio (handles different word orders)
    scores.append(fuzz.token_sort_ratio(normalized1, normalized2))
    
    # Token set ratio (handles partial matches better, e.g., "PUNE CAMP" vs "PUNE CAMP BRANCH")
    scores.append(fuzz.token_set_ratio(normalized1, normalized2))
    
    # Partial ratio (handles substring matches)
    scores.append(fuzz.partial_ratio(normalized1, normalized2))
    
    # If one string is a substring of another, boost the score
    if normalized1 in normalized2 or normalized2 in normalized1:
        scores.append(90.0)  # Boost for substring matches
    
    # Return the best score
    return float(max(scores))


def verify_bank_proof(
    document_data: bytes,
    content_type: str,
    account_number_input: str,
    ifsc_input: str,
    bank_name_input: str,
    branch_name_input: str,
) -> Dict[str, Any]:
    """
    Main verification function for bank proof documents.
    
    Extracts data from document and compares with user input according to rules:
    - Account Number: Exact match (after normalization)
    - IFSC Code: Exact match (case insensitive)
    - Bank Name: Fuzzy match >= 85
    - Branch Name: Fuzzy match >= 80
    
    Args:
        document_data: PDF or image file content as bytes
        content_type: MIME type of the file
        account_number_input: User-provided account number
        ifsc_input: User-provided IFSC code
        bank_name_input: User-provided bank name
        branch_name_input: User-provided branch name
        
    Returns:
        Dictionary with verification results:
        {
            "verification_status": "VERIFIED" | "FAILED",
            "account_number_match": bool,
            "ifsc_match": bool,
            "bank_name_match": bool,
            "branch_name_match": bool,
            "bank_name_score": float,
            "branch_name_score": float,
            "extracted_data": {
                "account_number": str | None,
                "ifsc_code": str | None,
                "bank_name": str | None,
                "branch_name": str | None
            },
            "details": dict
        }
    """
    logger.info("Starting bank proof verification")

    # Normalize inputs early so they can be used in extraction heuristics
    normalized_input_account = normalize_account_number(account_number_input)
    normalized_input_ifsc = normalize_ifsc_code(ifsc_input)
    
    # Try Gemini extraction first (if available)
    gemini_data = None
    if GEMINI_EXTRACTION_AVAILABLE:
        try:
            gemini_raw = extract_with_gemini(document_data, content_type)
            if gemini_raw:
                gemini_data = normalize_gemini_extracted_data(gemini_raw)
                logger.info("Gemini extraction successful, using Gemini data")
        except Exception as e:
            logger.warning("Gemini extraction failed, falling back to OCR: %s", e)
    
    # Extract text from document (for fallback OCR extraction)
    text = extract_text_from_document(document_data, content_type)
    
    # Helper: check if a normalized number appears in the document text (ignoring spaces/dashes)
    def find_normalized_number_in_text(doc_text: str, normalized_number: str) -> bool:
        if not doc_text or not normalized_number:
            return False
        # Keep only digits from the document text
        digits_only = re.sub(r"\D", "", doc_text)
        return normalized_number in digits_only

    # Extract fields from document
    # Use Gemini data if available, otherwise use OCR/regex extraction
    if gemini_data:
        # Use Gemini-extracted values, fallback to OCR if Gemini returned None/empty
        ocr_account_number = extract_account_number(text)
        pdf_account_number = gemini_data.get("account_number") or ocr_account_number
        pdf_ifsc = gemini_data.get("ifsc_code") or extract_ifsc_code(text)
        pdf_bank_name = gemini_data.get("bank_name") or extract_bank_name(text)
        pdf_branch_name = gemini_data.get("branch_name") or extract_branch_name(text)
        
        # Log which extraction method was used
        extraction_method = "Gemini (with OCR fallback)"
    else:
        # Fallback to traditional OCR/regex extraction
        pdf_account_number = extract_account_number(text)
        pdf_ifsc = extract_ifsc_code(text)
        pdf_bank_name = extract_bank_name(text)
        pdf_branch_name = extract_branch_name(text)
        extraction_method = "OCR/Regex"

    # If Gemini/OCR picked a different account number but the user-provided
    # normalized account number clearly appears in the document text, prefer
    # that value. This still ensures the number really exists in the PDF/image.
    if gemini_data and normalized_input_account:
        if find_normalized_number_in_text(text, normalized_input_account):
            pdf_account_number = normalized_input_account
    
    if not text.strip() and not gemini_data:
        return {
            "verification_status": "FAILED",
            "account_number_match": False,
            "ifsc_match": False,
            "bank_name_match": False,
            "branch_name_match": False,
            "bank_name_score": 0.0,
            "branch_name_score": 0.0,
            "extracted_data": {
                "account_number": None,
                "ifsc_code": None,
                "bank_name": None,
                "branch_name": None,
            },
            "details": {"message": "Could not extract any text from the document."},
        }
    
    logger.info(
        "Extracted from document (%s) - Account: %s, IFSC: %s, Bank: %s, Branch: %s",
        extraction_method,
        pdf_account_number,
        pdf_ifsc,
        pdf_bank_name,
        pdf_branch_name,
    )
        
    # Verify Account Number (exact match between document and user input)
    account_number_match = False
    if pdf_account_number and normalized_input_account:
        account_number_match = pdf_account_number == normalized_input_account
    elif not pdf_account_number:
        logger.warning("Account number not found in document")
    
    # Verify IFSC Code (exact match, case insensitive)
    ifsc_match = False
    if pdf_ifsc and normalized_input_ifsc:
        ifsc_match = pdf_ifsc == normalized_input_ifsc
    elif not pdf_ifsc:
        logger.warning("IFSC code not found in document")
    
    # Verify Bank Name (fuzzy match >= 85)
    bank_name_score = 0.0
    bank_name_match = False
    if pdf_bank_name and bank_name_input:
        bank_name_score = fuzzy_match_strings(pdf_bank_name, bank_name_input)
        bank_name_match = bank_name_score >= 85.0
    elif not pdf_bank_name:
        logger.warning("Bank name not found in document")
    
    # Verify Branch Name (fuzzy match >= 80)
    branch_name_score = 0.0
    branch_name_match = False
    if pdf_branch_name and branch_name_input:
        branch_name_score = fuzzy_match_strings(pdf_branch_name, branch_name_input)
        branch_name_match = branch_name_score >= 80.0
    elif not pdf_branch_name:
        logger.warning("Branch name not found in document")
    
    # Determine overall verification status
    if (
        account_number_match
        and ifsc_match
        and bank_name_match
        and branch_name_match
    ):
        verification_status = "VERIFIED"
    else:
        verification_status = "FAILED"
    
    logger.info(
        "Verification result - Status: %s, Account: %s, IFSC: %s, Bank: %s (%.2f), Branch: %s (%.2f)",
        verification_status,
        account_number_match,
        ifsc_match,
        bank_name_match,
        bank_name_score,
        branch_name_match,
        branch_name_score,
    )
    
    return {
        "verification_status": verification_status,
        "account_number_match": account_number_match,
        "ifsc_match": ifsc_match,
        "bank_name_match": bank_name_match,
        "branch_name_match": branch_name_match,
        "bank_name_score": bank_name_score,
        "branch_name_score": branch_name_score,
        "extracted_data": {
            "account_number": pdf_account_number,
            "ifsc_code": pdf_ifsc,
            "bank_name": pdf_bank_name,
            "branch_name": pdf_branch_name,
        },
        "details": {
            "normalized_input_account": normalized_input_account,
            "normalized_input_ifsc": normalized_input_ifsc,
        },
    }

