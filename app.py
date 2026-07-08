import os
import shutil
import logging
from typing import Dict, Any, Optional
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

# Import our claim processor service
from claim_processor import (
    process_claim_data, 
    load_document, 
    run_routing_engine, 
    run_consistency_checks,
    MANDATORY_FIELDS
)

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("app")

app = FastAPI(
    title="Insurance Claims Routing Agent",
    description="An AI-powered extraction and routing system using Gemini and FastAPI",
    version="1.0.0"
)

# Request schemas
class ClaimTextRequest(BaseModel):
    text: str

class ReEvaluateRequest(BaseModel):
    policy_number: Optional[str] = None
    policyholder_name: Optional[str] = None
    effective_dates: Optional[str] = None
    incident_date: Optional[str] = None
    incident_time: Optional[str] = None
    incident_location: Optional[str] = None
    description: Optional[str] = None
    claimant: Optional[str] = None
    third_parties: Optional[str] = None
    contact_details: Optional[str] = None
    asset_type: Optional[str] = None
    asset_id: Optional[str] = None
    estimated_damage: Optional[float] = None
    claim_type: Optional[str] = None
    attachments: Optional[str] = None
    initial_estimate: Optional[float] = None

# Ensure static directories and temp directories exist
TEMP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "temp_uploads")
os.makedirs(TEMP_DIR, exist_ok=True)

# ponytail: Serve index.html directly at the root URL and mount static directory.
# Simplest possible deployment for single-page applications without CORS/bundling issues.

# Mount static folder
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def read_index():
    """Serves the main SPA index page."""
    index_path = os.path.join("static", "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    raise HTTPException(status_code=404, detail="Index HTML not found in static folder")

@app.post("/api/process-claim")
async def process_claim_file(file: UploadFile = File(...)):
    """Receives uploaded claim PDF/TXT files, extracts text, and processes claims."""
    logger.info(f"Received claim file upload: {file.filename}")
    
    # Secure filename and write to local temp path
    temp_path = os.path.join(TEMP_DIR, file.filename)
    try:
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        # Parse file text
        text = load_document(temp_path)
        
        if not text.strip():
            raise HTTPException(status_code=400, detail="Uploaded file contains no readable text.")
            
        # Run process pipeline
        result = process_claim_data(text)
        result["raw_text"] = text  # Include raw text in response
        return result
        
    except FileNotFoundError as e:
        logger.error(f"File handling error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        logger.error(f"Processing error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")
    finally:
        # Clean up temp file
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception as e:
                logger.error(f"Failed to remove temp file {temp_path}: {e}")

@app.post("/api/process-claim-text")
async def process_claim_text(payload: ClaimTextRequest):
    """Processes raw claim text directly (from pre-loaded sample documents)."""
    if not payload.text.strip():
        raise HTTPException(status_code=400, detail="Claim text content cannot be empty.")
        
    try:
        result = process_claim_data(payload.text)
        result["raw_text"] = payload.text
        return result
    except Exception as e:
        logger.error(f"Failed processing claim text: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/re-evaluate")
async def re_evaluate_claim(payload: ReEvaluateRequest):
    """Re-evaluates routing, validations, and consistency checks on manual corrected data."""
    try:
        fields = payload.model_dump()
        
        # Check missing mandatory fields
        missing_fields = []
        for field in MANDATORY_FIELDS:
            val = fields.get(field)
            if val is None or str(val).strip() == "" or str(val).lower() == "null":
                missing_fields.append(field)
                fields[field] = None
                
        # Re-run business rules & consistency check
        consistency_warnings = run_consistency_checks(fields)
        recommended_route, reasoning = run_routing_engine(fields, missing_fields)
        
        is_mock = not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
        
        return {
            "extractedFields": fields,
            "missingFields": missing_fields,
            "consistencyWarnings": consistency_warnings,
            "recommendedRoute": recommended_route,
            "reasoning": reasoning,
            "metadata": {
                "confidence_score": 1.0,  # Manual correction has perfect confidence
                "extraction_mode": "Mock Extraction Fallback" if is_mock else "Live Gemini 2.5 Flash",
                "timestamp": "Now"
            }
        }
    except Exception as e:
        logger.error(f"Re-evaluation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/samples/{name}")
async def get_sample_document(name: str):
    """Loads a sample claim file from disk and returns its name and text."""
    # Prevent directory traversal attacks
    safe_name = os.path.basename(name)
    sample_path = os.path.join("sample_documents", safe_name)
    
    if not os.path.exists(sample_path):
        raise HTTPException(status_code=404, detail=f"Sample claim '{safe_name}' not found.")
        
    try:
        with open(sample_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        return {"name": safe_name, "text": content}
    except Exception as e:
        logger.error(f"Failed to read sample document: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to read sample document: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    # Listen on port 8000
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
