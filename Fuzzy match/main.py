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


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
)
logger = logging.getLogger("card_verification_api")


app = FastAPI(
    title="Credit Card Verification API",
    version="1.0.0",
    description="API to verify credit card details using strict and fuzzy matching rules.",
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
    text = extract_text_from_pdf_bytes(data)

    if not text.strip():
        return CardVerificationResponse(
            status="error",
            card_number_match=False,
            details={"message": "Could not extract any text from the PDF."},
        )

    # 1. Extract and compare card number
    pdf_card_number = find_card_number_in_text(text)
    if not pdf_card_number:
        logger.info("No card number detected in uploaded PDF")
        return CardVerificationResponse(
            status="fail",
            card_number_match=False,
            bank_match=False,
            details={"message": "No credit card number detected in PDF."},
        )

    card_number_match = pdf_card_number == normalized_input_card

    # 2. Fuzzy bank name comparison
    bank_result = find_best_bank_match_in_text(text, bank_name)
    bank_score = bank_result["score"]
    bank_match = bool(bank_score >= 85.0)

    if card_number_match and bank_match:
        status = "match"
    else:
        status = "fail"

    logger.info(
        "PDF verification result - status=%s, card_number_match=%s, bank_match=%s, bank_score=%.2f",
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


@app.get("/health")
async def health_check():
    """
    Lightweight health check endpoint.
    """
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)


