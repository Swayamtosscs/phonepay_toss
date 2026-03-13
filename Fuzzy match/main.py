from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from rapidfuzz import fuzz
import logging
import re
from io import BytesIO
import os

import pdfplumber
from pdf2image import convert_from_bytes
import pytesseract

# Import bank proof verification module
from bank_proof_verification import verify_bank_proof, validate_passbook_fields

# Import Gemini extraction module
try:
    from gemini_extraction import extract_with_gemini, normalize_gemini_extracted_data
    GEMINI_EXTRACTION_AVAILABLE = True
except ImportError:
    GEMINI_EXTRACTION_AVAILABLE = False
    logger.warning("Gemini extraction module not available")


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
)
logger = logging.getLogger("card_verification_api")


app = FastAPI(
    title="Document Verification API",
    version="1.0.0",
    description="API to verify credit card and bank proof documents using strict and fuzzy matching rules.",
)

# CORS config so frontend (e.g. http://localhost:6001) can call the API from browser
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:6000",
        "http://localhost:6001",
        "http://localhost:6002",
        "http://127.0.0.1:6000",
        "http://127.0.0.1:6001",
        "http://127.0.0.1:6002",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CardVerificationResponse(BaseModel):
    status: str
    card_number_match: bool
    bank_match: Optional[bool] = None
    bank_score: Optional[float] = None
    details: Optional[Dict[str, Any]] = None


class BankProofVerificationResponse(BaseModel):
    verification_status: str
    account_number_match: bool
    ifsc_match: bool
    bank_name_match: bool
    branch_name_match: bool
    bank_name_score: float
    branch_name_score: float
    extracted_data: Dict[str, Optional[str]]
    details: Optional[Dict[str, Any]] = None


class FieldValidationResult(BaseModel):
    extracted_value: Optional[str] = None
    similarity_score: float
    status: str


class PassbookValidationResponse(BaseModel):
    account_holder_name: FieldValidationResult
    account_number: FieldValidationResult
    ifsc_code: FieldValidationResult
    bank_name: FieldValidationResult


# Matches 13–19 digits, allowing spaces or hyphens between them (e.g. 4111 1111 1111 1111)
CARD_NUMBER_REGEX = re.compile(r"(?:\d[ -]?){13,19}")

# Optional Poppler path for pdf2image (helps on Windows when PATH differs)
POPPLER_PATH = os.getenv("POPPLER_PATH")  # e.g. C:\poppler\poppler-25.12.0\Library\bin


@app.exception_handler(Exception)
async def generic_exception_handler(_, exc: Exception):
    """
    Catch-all exception handler to ensure the API never crashes
    and always returns a valid JSON response.
    """
    logger.exception("Unhandled exception occurred: %s", exc)
    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "message": "An internal error occurred. Please try again later.",
        },
    )


def extract_text_from_pdf_bytes(data: bytes) -> str:
    """
    Extract text from a PDF file (in-memory bytes).

    1. Try normal text extraction with pdfplumber.
    2. If that returns (almost) nothing, fall back to OCR using pdf2image + pytesseract
       so that scanned/image PDFs (e.g., card photos) also work.
    """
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


def normalize_card_number(value: str) -> str:
    """Keep only digits from a card number string."""
    return re.sub(r"\D", "", value or "")


def normalize_bank_string(value: str) -> str:
    """
    Normalize bank name strings by:
    - keeping only letters and spaces
    - lowercasing
    - collapsing multiple spaces
    """
    if not value:
        return ""
    # Keep only alphabetic characters and spaces
    cleaned = re.sub(r"[^A-Za-z\s]+", " ", value)
    # Collapse multiple spaces and lowercase
    cleaned = re.sub(r"\s+", " ", cleaned).strip().lower()
    return cleaned


def find_card_number_in_text(text: str) -> Optional[str]:
    """
    Find any plausible card number in the text.
    """
    for match in CARD_NUMBER_REGEX.finditer(text):
        candidate_raw = match.group(0)
        candidate = normalize_card_number(candidate_raw)
        if 13 <= len(candidate) <= 19:
            return candidate
    return None


def find_best_bank_match_in_text(text: str, input_bank_name: str) -> Dict[str, Any]:
    """
    Search the PDF text for the line that best matches the input bank name using fuzzy matching.
    Returns {'best_candidate': str, 'score': float}.
    """
    if not text.strip() or not input_bank_name:
        return {"best_candidate": None, "score": 0.0}

    normalized_input = normalize_bank_string(input_bank_name)
    if not normalized_input:
        return {"best_candidate": None, "score": 0.0}

    input_tokens = set(normalized_input.split())

    best_score = 0.0
    best_candidate = None

    for line in text.splitlines():
        clean_line = line.strip()
        if not clean_line:
            continue
        # Use normalized versions for comparison to reduce OCR noise
        normalized_line = normalize_bank_string(clean_line)
        if not normalized_line:
            continue

        score = fuzz.token_sort_ratio(normalized_line, normalized_input)

        # Boost score when most of the key tokens match (helps with noisy OCR words)
        line_tokens = set(normalized_line.split())
        if input_tokens and line_tokens:
            common = input_tokens & line_tokens
            overlap_ratio = len(common) / len(input_tokens)
            if overlap_ratio >= 2 / 3 and score >= 60:
                # Treat as strong match despite extra noisy tokens like "platinum"
                score = max(score, 90.0)

        if score > best_score:
            best_score = float(score)
            best_candidate = clean_line

    return {"best_candidate": best_candidate, "score": best_score}


@app.post("/verify-card-from-pdf", response_model=CardVerificationResponse)
async def verify_card_from_pdf(
    file: UploadFile = File(...),
    card_number: str = Form(...),
    bank_name: str = Form(...),
) -> CardVerificationResponse:
    """
    Verify card details by uploading a PDF (e.g., card statement or scanned document).

    - Extracts text from the uploaded PDF.
    - Detects a credit card number and bank name-like text from the PDF.
    - Compares PDF-extracted values ONLY with user-provided inputs
      (no dataset lookups).
    """
    logger.info("Received PDF upload for verification: filename=%s", file.filename)

    if file.content_type not in ("application/pdf", "application/x-pdf"):
        return CardVerificationResponse(
            status="error",
            card_number_match=False,
            details={"message": "Only PDF files are supported."},
        )

    # Normalize input card number
    normalized_input_card = normalize_card_number(card_number)
    if not normalized_input_card or not (13 <= len(normalized_input_card) <= 19):
        return CardVerificationResponse(
            status="error",
            card_number_match=False,
            details={
                "message": "Invalid card_number input. Expected 13–19 digits after removing spaces/dashes."
            },
        )

    data = await file.read()
    
    # Try Gemini extraction first (if available)
    gemini_data = None
    if GEMINI_EXTRACTION_AVAILABLE:
        try:
            gemini_raw = extract_with_gemini(data, file.content_type)
            if gemini_raw:
                gemini_data = normalize_gemini_extracted_data(gemini_raw)
                logger.info("Gemini extraction successful, using Gemini data")
        except Exception as e:
            logger.warning("Gemini extraction failed, falling back to OCR: %s", e)
    
    # Extract text from document (for fallback OCR extraction)
    text = extract_text_from_pdf_bytes(data)

    # Extract card number and bank name
    # Use Gemini data if available, otherwise use OCR/regex extraction
    if gemini_data and gemini_data.get("credit_card_number"):
        # Use Gemini-extracted card number
        pdf_card_number = gemini_data.get("credit_card_number")
        extraction_method = "Gemini"
    else:
        # Fallback to traditional OCR/regex extraction
        pdf_card_number = find_card_number_in_text(text)
        extraction_method = "OCR/Regex"
    
    if not pdf_card_number:
        logger.info("No card number detected in uploaded PDF (%s)", extraction_method)
        return CardVerificationResponse(
            status="fail",
            card_number_match=False,
            bank_match=False,
            details={"message": "No credit card number detected in PDF."},
        )

    card_number_match = pdf_card_number == normalized_input_card

    # 2. Fuzzy bank name comparison
    # Use Gemini bank name if available, otherwise use OCR text search
    if gemini_data and gemini_data.get("bank_name"):
        # Use Gemini-extracted bank name for fuzzy matching
        # Still use existing fuzzy matching logic (unchanged)
        pdf_bank_name = gemini_data.get("bank_name")
        normalized_input = normalize_bank_string(bank_name)
        normalized_pdf = normalize_bank_string(pdf_bank_name)
        bank_score = fuzz.token_sort_ratio(normalized_pdf, normalized_input) if normalized_input and normalized_pdf else 0.0
        bank_match = bool(bank_score >= 85.0)
        bank_result = {"best_candidate": pdf_bank_name, "score": bank_score}
    else:
        # Fallback to traditional OCR text search with fuzzy matching
        bank_result = find_best_bank_match_in_text(text, bank_name)
        bank_score = bank_result["score"]
        bank_match = bool(bank_score >= 85.0)

    if card_number_match and bank_match:
        status = "match"
    else:
        status = "fail"

    logger.info(
        "PDF verification result (%s) - status=%s, card_number_match=%s, bank_match=%s, bank_score=%.2f",
        extraction_method,
        status,
        card_number_match,
        bank_match,
        bank_score,
    )

    return CardVerificationResponse(
        status=status,
        card_number_match=card_number_match,
        bank_match=bank_match,
        bank_score=bank_score,
        details={
            "pdf_card_number": pdf_card_number,
            "normalized_input_card": normalized_input_card,
            "best_bank_candidate": bank_result["best_candidate"],
        },
    )


@app.post("/verify-bank-proof", response_model=BankProofVerificationResponse)
async def verify_bank_proof_endpoint(
    file: UploadFile = File(...),
    account_number: str = Form(...),
    ifsc_code: str = Form(...),
    bank_name: str = Form(...),
    branch_name: str = Form(...),
) -> BankProofVerificationResponse:
    """
    Verify bank proof document by uploading a PDF or image file.
    
    The API extracts the following fields from the document:
    - Account Number
    - IFSC Code
    - Bank Name
    - Branch Name
    
    Verification rules:
    - Account Number: Must match exactly (after normalization)
    - IFSC Code: Must match exactly (case insensitive)
    - Bank Name: Fuzzy match >= 85
    - Branch Name: Fuzzy match >= 80
    
    Returns VERIFIED only if all conditions are met, otherwise FAILED.
    
    Args:
        file: PDF or image file (JPEG, PNG, etc.)
        account_number: User-provided account number
        ifsc_code: User-provided IFSC code
        bank_name: User-provided bank name
        branch_name: User-provided branch name
        
    Returns:
        BankProofVerificationResponse with verification results
    """
    logger.info("Received bank proof document upload: filename=%s", file.filename)
    
    # Validate file type
    content_type = file.content_type or ""
    supported_types = [
        "application/pdf",
        "application/x-pdf",
        "image/jpeg",
        "image/jpg",
        "image/png",
        "image/tiff",
        "image/bmp",
    ]
    
    if content_type not in supported_types:
        return BankProofVerificationResponse(
            verification_status="FAILED",
            account_number_match=False,
            ifsc_match=False,
            bank_name_match=False,
            branch_name_match=False,
            bank_name_score=0.0,
            branch_name_score=0.0,
            extracted_data={
                "account_number": None,
                "ifsc_code": None,
                "bank_name": None,
                "branch_name": None,
            },
            details={"message": f"Unsupported file type: {content_type}. Supported types: PDF, JPEG, PNG, TIFF, BMP."},
        )
    
    # Validate inputs
    if not account_number or not account_number.strip():
        return BankProofVerificationResponse(
            verification_status="FAILED",
            account_number_match=False,
            ifsc_match=False,
            bank_name_match=False,
            branch_name_match=False,
            bank_name_score=0.0,
            branch_name_score=0.0,
            extracted_data={
                "account_number": None,
                "ifsc_code": None,
                "bank_name": None,
                "branch_name": None,
            },
            details={"message": "Account number is required."},
        )
    
    if not ifsc_code or not ifsc_code.strip():
        return BankProofVerificationResponse(
            verification_status="FAILED",
            account_number_match=False,
            ifsc_match=False,
            bank_name_match=False,
            branch_name_match=False,
            bank_name_score=0.0,
            branch_name_score=0.0,
            extracted_data={
                "account_number": None,
                "ifsc_code": None,
                "bank_name": None,
                "branch_name": None,
            },
            details={"message": "IFSC code is required."},
        )
    
    if not bank_name or not bank_name.strip():
        return BankProofVerificationResponse(
            verification_status="FAILED",
            account_number_match=False,
            ifsc_match=False,
            bank_name_match=False,
            branch_name_match=False,
            bank_name_score=0.0,
            branch_name_score=0.0,
            extracted_data={
                "account_number": None,
                "ifsc_code": None,
                "bank_name": None,
                "branch_name": None,
            },
            details={"message": "Bank name is required."},
        )
    
    if not branch_name or not branch_name.strip():
        return BankProofVerificationResponse(
            verification_status="FAILED",
            account_number_match=False,
            ifsc_match=False,
            bank_name_match=False,
            branch_name_match=False,
            bank_name_score=0.0,
            branch_name_score=0.0,
            extracted_data={
                "account_number": None,
                "ifsc_code": None,
                "bank_name": None,
                "branch_name": None,
            },
            details={"message": "Branch name is required."},
        )
    
    # Read file data
    try:
        data = await file.read()
    except Exception as e:
        logger.exception("Failed to read file: %s", e)
        return BankProofVerificationResponse(
            verification_status="FAILED",
            account_number_match=False,
            ifsc_match=False,
            bank_name_match=False,
            branch_name_match=False,
            bank_name_score=0.0,
            branch_name_score=0.0,
            extracted_data={
                "account_number": None,
                "ifsc_code": None,
                "bank_name": None,
                "branch_name": None,
            },
            details={"message": f"Failed to read file: {str(e)}"},
        )
    
    # Perform verification
    try:
        result = verify_bank_proof(
            document_data=data,
            content_type=content_type,
            account_number_input=account_number,
            ifsc_input=ifsc_code,
            bank_name_input=bank_name,
            branch_name_input=branch_name,
        )
        
        return BankProofVerificationResponse(**result)
    
    except Exception as e:
        logger.exception("Verification failed: %s", e)
        return BankProofVerificationResponse(
            verification_status="FAILED",
            account_number_match=False,
            ifsc_match=False,
            bank_name_match=False,
            branch_name_match=False,
            bank_name_score=0.0,
            branch_name_score=0.0,
            extracted_data={
                "account_number": None,
                "ifsc_code": None,
                "bank_name": None,
                "branch_name": None,
            },
            details={"message": f"Verification error: {str(e)}"},
        )


@app.post("/validate-passbook-pdf", response_model=PassbookValidationResponse)
async def validate_passbook_pdf(
    file: UploadFile = File(...),
    account_holder_name: str = Form(...),
    account_number: str = Form(...),
    ifsc_code: str = Form(...),
    bank_name: str = Form(...),
) -> PassbookValidationResponse:
    """
    Dynamically validate any bank passbook PDF by comparing user-entered fields
    against text extracted from the document.

    This endpoint does not rely on bank-specific templates and works purely
    from the extracted text plus fuzzy matching.
    """
    logger.info("Received passbook PDF for dynamic validation: filename=%s", file.filename)

    if file.content_type not in ("application/pdf", "application/x-pdf"):
        return JSONResponse(
            status_code=400,
            content={
                "detail": "Only PDF files are supported for passbook validation.",
            },
        )

    data = await file.read()

    try:
        result = validate_passbook_fields(
            document_data=data,
            content_type=file.content_type,
            account_holder_name_input=account_holder_name,
            account_number_input=account_number,
            ifsc_input=ifsc_code,
            bank_name_input=bank_name,
        )
        return PassbookValidationResponse(**result)
    except Exception as e:
        logger.exception("Dynamic passbook validation failed: %s", e)
        return JSONResponse(
            status_code=500,
            content={
                "detail": f"Validation error: {str(e)}",
            },
        )

@app.get("/health")
async def health_check():
    """
    Lightweight health check endpoint.
    """
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)


