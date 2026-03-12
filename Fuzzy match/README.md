## Credit Card Verification API (Fuzzy Match)

This is a small FastAPI service that verifies credit card data using strict and fuzzy matching rules.

### Tech Stack

- **Backend**: FastAPI (Python)
- **Fuzzy Matching**: RapidFuzz
- **Validation**: Pydantic
- **Storage**: In-memory dataset (easily replaceable with PostgreSQL or another DB)
- **PDF Text Extraction**:
  - First tries normal text extraction (PyPDF2)
  - If PDF is a scanned/image document, falls back to OCR (pdf2image + pytesseract)

### Files

- `main.py` – FastAPI application with `/verify-card` endpoint and validation logic
- `dataset.py` – In-memory card dataset used for matching
- `requirements.txt` – Python dependencies for this microservice
- `verify-card-from-pdf` endpoint – Upload a PDF and verify card details extracted from it

> **Note:** For OCR on scanned PDFs you must have:
> - Poppler installed and on PATH (for `pdf2image` on Windows)
> - Tesseract OCR installed and on PATH (for `pytesseract`)

### Install & Run

1. **Create & activate a virtual environment (recommended)**

   ```bash
   cd "D:\phone peee\pp\Fuzzy match"
   python -m venv venv
   venv\Scripts\activate
   ```

2. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

3. **Run the server**

   ```bash
   uvicorn main:app --host 0.0.0.0 --port 8000 --reload
   ```

4. **Open API docs**

   Visit:

   - Swagger UI: `http://localhost:8000/docs`
   - ReDoc: `http://localhost:8000/redoc`

### Dataset

The example dataset is defined in `[dataset.py](mdc:Fuzzy match/dataset.py)` as `CARD_DATASET`, mapping `card_number` to:

- `bank_name`
- `card_holder_name`
- `card_type`
- `country`

You can safely extend or replace this dataset, or swap it with a real database.

### Verification Rules

- **Card number (strict)**:
  - Must exist in the dataset.
  - If it does not exist: `status = "not_found"`, `card_number_match = false`.
- **Bank name (strict)**:
  - Must equal the bank stored for that card number.
  - If not equal: `status = "bank_mismatch"`.
- **Card holder name (fuzzy)**:
  - If provided:
    - Uses RapidFuzz `token_sort_ratio`.
    - Accepts match if score ≥ 80.
    - If below threshold: `status = "name_mismatch"`, `name_match = false`, `name_score` populated.
  - If not provided:
    - Request still succeeds with `status = "verified_without_name"`, `name_match = null`.

### Example Requests

#### 1. Full Match (with name)

```bash
curl -X POST "http://localhost:8000/verify-card" ^
  -H "Content-Type: application/json" ^
  -d "{\"card_number\": \"4111111111111111\", \"card_holder_name\": \"Rahul Sharma\", \"bank_name\": \"HDFC Bank\"}"
```

**Possible response:**

```json
{
  "status": "verified",
  "card_number_match": true,
  "bank_match": true,
  "name_match": true,
  "name_score": 92.0
}
```

#### 2. Name Missing

```bash
curl -X POST "http://localhost:8000/verify-card" ^
  -H "Content-Type: application/json" ^
  -d "{\"card_number\": \"4111111111111111\", \"bank_name\": \"HDFC Bank\"}"
```

**Possible response:**

```json
{
  "status": "verified_without_name",
  "card_number_match": true,
  "bank_match": true,
  "name_match": null,
  "name_score": null
}
```

#### 3. Name Mismatch

```bash
curl -X POST "http://localhost:8000/verify-card" ^
  -H "Content-Type: application/json" ^
  -d "{\"card_number\": \"4111111111111111\", \"card_holder_name\": \"Random Name\", \"bank_name\": \"HDFC Bank\"}"
```

**Possible response:**

```json
{
  "status": "name_mismatch",
  "card_number_match": true,
  "bank_match": true,
  "name_match": false,
  "name_score": 63.0
}
```

#### 4. Bank Mismatch

```bash
curl -X POST "http://localhost:8000/verify-card" ^
  -H "Content-Type: application/json" ^
  -d "{\"card_number\": \"4111111111111111\", \"bank_name\": \"ICICI Bank\"}"
```

**Possible response:**

```json
{
  "status": "bank_mismatch",
  "card_number_match": true,
  "bank_match": false,
  "name_match": null,
  "name_score": null
}
```

#### 5. Card Not Found

```bash
curl -X POST "http://localhost:8000/verify-card" ^
  -H "Content-Type: application/json" ^
  -d "{\"card_number\": \"9999999999999999\", \"bank_name\": \"HDFC Bank\"}"
```

**Possible response:**

```json
{
  "status": "not_found",
  "card_number_match": false,
  "bank_match": null,
  "name_match": null,
  "name_score": null
}
```

### Notes

- The API is designed not to crash: all unhandled exceptions are converted into JSON responses.
- The structure is easy to extend for fraud detection (e.g., velocity checks, blacklists, risk scores).

### Uploading a PDF and Matching Fields

You can upload a PDF (for example, a statement or a scanned card document) and let the API extract the card number and match it against the dataset.

- **Endpoint**: `POST /verify-card-from-pdf`
- **Content-Type**: `multipart/form-data`
- **Fields**:
  - `file` – PDF file (required)
  - `bank_name` – optional expected bank name (strict check)
  - `card_holder_name` – optional expected cardholder name (fuzzy check)

The service:

- Extracts text from the PDF using PyPDF2.
- Looks for a 13–19 digit number that exists in `CARD_DATASET`.
- Once found, reuses the same strict and fuzzy matching rules as `/verify-card`.

#### Example: PDF Upload with Optional Fields

```bash
curl -X POST "http://localhost:8000/verify-card-from-pdf" ^
  -H "accept: application/json" ^
  -F "file=@\"C:\path\to\your\statement.pdf\";type=application/pdf" ^
  -F "bank_name=HDFC Bank" ^
  -F "card_holder_name=Rahul Sharma"
```

If the PDF contains a card number like `4111111111111111` that exists in the dataset, the API will:

- Use that card number as the source of truth.
- Compare the optional `bank_name` and `card_holder_name` against the dataset using the same rules as JSON input.



