# Insurance Claims: AI-Powered Claim Extraction & Routing Agent

Insurance Claims is a professional, enterprise-grade insurance claim processing pipeline that extracts policy details, validates data completeness, performs cross-field consistency audits, and routes claims dynamically using FastAPI, Gemini 2.5 Flash, and a responsive web dashboard.

---

## 🏗️ Architecture Pipeline

```text
       📄 Claim Document (PDF / TXT)
                    │
                    ▼
          [ ⚙️ Document Parser ]
         (pdfplumber / File Reader)
                    │
                    ▼
     [ 🧠 AI Extraction Agent (Gemini) ]
  (Or Fallback Regex-based Heuristics Parser)
                    │
                    ▼
       [ 📂 Pydantic Field Validation ]
       (Ensures 13 mandatory fields present)
                    │
                    ▼
       [ 🔍 Cross-Field Consistency Check ]
      (Claimant vs Holder, Date range check,
        Estimate vs Damage cost variance)
                    │
                    ▼
        [ ⚡ Business Routing Engine ]
   (Manual Review, Investigation, Specialist,
        Fast Track, Standard Processing)
                    │
                    ▼
       [ 📊 Modern Responsive Portal ]
        (Light/Dark Dashboard & Auditing)
```

---

## ✨ Features

- **Multi-Format Parsing**: Extracts text cleanly from raw text files and structural PDFs using `pdfplumber`.
- **Hybrid Extraction Engine**:
  - **Live Mode**: Utilizes `google-genai` and `gemini-2.5-flash` with structured Pydantic schemas.
  - **Mock Fallback Mode**: Features a robust, regex-based heuristics parser to extract structured information dynamically from raw text without requiring a Gemini API key.
- **Strict Business Routing Rules**:
  - 🛠️ **Manual Review**: Triggered if any mandatory details are missing.
  - 🚨 **Investigation**: Triggered if fraud keywords (e.g., _staged, suspicious, inconsistent_) are detected in the description.
  - 🩺 **Specialist Queue**: Direct routing for bodily injury claims.
  - 🟢 **Fast Track**: Automated queue for vehicle damages under $25,000.
  - 🔵 **Standard Processing**: Default queue for complete claims.
- **Cross-Field Audits**:
  - Compares Claimant name against the Policyholder name.
  - Checks if the incident date falls within the policy effective period.
  - Raises alerts if the initial repair estimate differs from the estimated damage by >20%.
- **Responsive Dashboard UI**:
  - Customized dark/light themes with a toggle switch.
  - Drag-and-drop file upload zone.
  - Direct template preloading for demonstration claims.
  - Interactive, editable fields form for manual corrections and route recalculation.
  - Execution metrics panel showing latency, mode, and confidence scores.

---

## 🛠️ Technology Stack

- **Backend**: Python, [FastAPI](https://fastapi.tiangolo.com/), [Uvicorn](https://www.uvicorn.org/) (High-performance HTTP server)
- **AI / LLM Integration**: [Google GenAI SDK](https://github.com/google/generative-ai-python) & [Gemini 2.5 Flash](https://deepmind.google/technologies/gemini/#introduction) (Structured schema JSON output)
- **Validation & Structuring**: [Pydantic v2](https://docs.pydantic.dev/) (Strict type constraints & metadata schemas)
- **PDF Extraction**: [pdfplumber](https://github.com/jasonmc/pdfplumber) (High-fidelity text and layout parsing)
- **Frontend SPA**:
  - **HTML5 & Semantic Elements**: Responsive dashboard structure.
  - **CSS3 Design System**: Custom HSL color variables, Light/Dark themes, flex grids, and micro-animations.
  - **Vanilla JavaScript**: Drag-and-drop file uploader, live form recalc, dynamic route visualization.
- **Configuration**: `python-dotenv` (Secure environment key storage)

---

## 📂 Project Structure

```text
insurance-claims-agent/
│
├── app.py                   # FastAPI Application (API Router & Server)
├── claim_processor.py       # Claims Processor Core (Extraction, Validation & Rules)
├── requirements.txt         # Project Dependencies
├── test_processor.py        # Automated Test Runner
│
├── sample_documents/        # Sample claim cases
│   ├── claim1_fast_track.txt
│   ├── claim2_manual_review.txt
│   ├── claim3_specialist.txt
│   ├── claim4_investigation.txt
│   └── claim_samp_3_gpt.txt
│
└── static/                  # Single Page Application Frontend
    ├── index.html           # SPA Dashboard HTML Layout
    ├── style.css            # Custom Blue Design System (Responsive & Light/Dark)
    └── app.js               # Frontend Controller (Uploader, Theme, Form Recalc)
```

---

## 🚀 Setup & Installation

### 1. Initialize Virtual Environment

Create and activate a Python virtual environment:

```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install Dependencies

Install the required packages:

```bash
pip install -r requirements.txt
```

### 3. Configure API Keys (Optional)

To run live extractions with Gemini, create a `.env` file in the root directory and add your Google API key:

```env
GEMINI_API_KEY=your_gemini_api_key_here
```

_Note: If no key is set, the application automatically runs in dynamic heuristics fallback mode._

---

## 💻 Running the Application

Start the Uvicorn web server:

```bash
.venv\Scripts\activate.bat
python app.py
```

Open your browser and navigate to: **`http://127.0.0.1:8000`**

---

## 🧪 Testing

Run the automated test suite to verify routing decisions and consistency warnings:

```bash
python test_processor.py
```

---

## 🔌 API Documentation

FastAPI provides interactive Swagger API documentation. Once the server is running, navigate to:

- **Interactive Docs**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Redoc**: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

### Key Endpoints:

- `POST /api/process-claim`: Accepts a PDF/TXT multipart file upload, extracts fields, and routes the claim.
- `POST /api/process-claim-text`: Processes raw claim text directly.
- `POST /api/re-evaluate`: Recalculates validation checks and routes for manually edited fields.
- `GET /api/samples/{name}`: Fetches sample claim files.
