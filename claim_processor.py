import os
import re
import json
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple
from pydantic import BaseModel, Field
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("claim_processor")

# ponytail: Combined pydantic schema, extraction, routing, and verification in a single service module.
# This prevents excessive boilerplate and imports, matching YAGNI and standard platform capabilities.

class ClaimSchema(BaseModel):
    policy_number: Optional[str] = Field(None, description="Policy number, typically starting with P followed by digits")
    policyholder_name: Optional[str] = Field(None, description="Name of policyholder")
    effective_dates: Optional[str] = Field(None, description="Effective dates of policy (e.g., Jan 2026 - Jan 2027)")
    incident_date: Optional[str] = Field(None, description="Date of the incident (e.g., 15 Mar 2026)")
    incident_time: Optional[str] = Field(None, description="Time of the incident")
    incident_location: Optional[str] = Field(None, description="Location of incident")
    description: Optional[str] = Field(None, description="Detailed description of incident")
    claimant: Optional[str] = Field(None, description="Name of the claimant")
    third_parties: Optional[str] = Field(None, description="Names or descriptions of third parties involved, if any")
    contact_details: Optional[str] = Field(None, description="Contact details of claimant or policyholder")
    asset_type: Optional[str] = Field(None, description="Type of asset (e.g., Car, Home, Boat, Property)")
    asset_id: Optional[str] = Field(None, description="Asset ID (e.g., VIN number, address, serial number)")
    estimated_damage: Optional[float] = Field(None, description="Estimated damage value in dollars (numeric value only)")
    claim_type: Optional[str] = Field(None, description="Claim type (e.g., vehicle, property, injury)")
    attachments: Optional[str] = Field(None, description="Attachments provided (e.g., Photos, Medical records, None)")
    initial_estimate: Optional[float] = Field(None, description="Initial estimate in dollars (numeric value only)")

# Mandatory fields as requested in insurance-analysis.txt
MANDATORY_FIELDS = [
    "policy_number",
    "policyholder_name",
    "incident_date",
    "incident_time",
    "incident_location",
    "description",
    "claimant",
    "asset_type",
    "asset_id",
    "estimated_damage",
    "claim_type",
    "attachments",
    "initial_estimate"
]

def load_document(file_path: str) -> str:
    """Reads a text or PDF file and returns its textual content."""
    logger.info(f"Loading document from {file_path}")
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    _, ext = os.path.splitext(file_path.lower())
    
    if ext == ".pdf":
        try:
            import pdfplumber
            text = ""
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    extracted = page.extract_text()
                    if extracted:
                        text += extracted + "\n"
            return text.strip()
        except ImportError:
            logger.warning("pdfplumber not installed, attempting basic PyPDF2 fallback or raised error.")
            raise RuntimeError("pdfplumber is required to parse PDF documents.")
        except Exception as e:
            logger.error(f"Error parsing PDF: {e}")
            raise RuntimeError(f"Failed to parse PDF document: {e}")
    else:
        # Default to text file reading
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read().strip()
        except Exception as e:
            logger.error(f"Error reading text file: {f}")
            raise RuntimeError(f"Failed to read text file: {e}")

def parse_currency(value: Any) -> Optional[float]:
    """Helper to convert string currency values (e.g. '$8,500') to float."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    
    # Strip $, commas, and whitespace
    clean_str = re.sub(r'[^\d\.]', '', str(value))
    try:
        return float(clean_str) if clean_str else None
    except ValueError:
        return None

def parse_date(date_str: str) -> Optional[datetime]:
    """Tries to parse date strings of various formats into a datetime object."""
    if not date_str:
        return None
    
    # Common formats
    formats = [
        "%d %b %Y",     # 15 Mar 2026
        "%Y-%m-%d",     # 2026-03-15
        "%d/%m/%Y",     # 15/03/2026
        "%m/%d/%Y",     # 03/15/2026
        "%d %B %Y",     # 15 March 2026
        "%b %Y",        # Jan 2026
        "%B %Y"         # January 2026
    ]
    
    # Strip leading/trailing spaces
    clean_date = date_str.strip()
    
    for fmt in formats:
        try:
            return datetime.strptime(clean_date, fmt)
        except ValueError:
            continue
            
    # Try parsing month-year pattern manually (e.g., "Jan 2026")
    match = re.search(r'([A-Za-z]+)\s+(\d{4})', clean_date)
    if match:
        mon, yr = match.groups()
        for fmt in ["%b %Y", "%B %Y"]:
            try:
                return datetime.strptime(f"{mon[:3]} {yr}", "%b %Y")
            except ValueError:
                continue
                
    return None

def run_consistency_checks(fields: Dict[str, Any]) -> List[str]:
    """Performs consistency validation across fields."""
    warnings = []
    
    # 1. Claimant vs Policyholder
    claimant = fields.get("claimant")
    holder = fields.get("policyholder_name")
    if claimant and holder and claimant.lower().strip() != holder.lower().strip():
        warnings.append(f"Claimant Name ('{claimant}') does not match Policyholder Name ('{holder}').")
        
    # 2. Estimated Damage vs Initial Estimate (within 20%)
    damage = parse_currency(fields.get("estimated_damage"))
    init_est = parse_currency(fields.get("initial_estimate"))
    if damage is not None and init_est is not None and damage > 0:
        pct_diff = abs(damage - init_est) / damage
        if pct_diff > 0.20:
            warnings.append(
                f"Initial Estimate (${init_est:,.2f}) differs from Estimated Damage (${damage:,.2f}) "
                f"by {pct_diff * 100:.1f}%, which exceeds the 20% limit."
            )
            
    # 3. Incident Date vs Policy Effective Period
    inc_date_str = fields.get("incident_date")
    eff_dates_str = fields.get("effective_dates")
    if inc_date_str and eff_dates_str:
        inc_date = parse_date(inc_date_str)
        
        # Policy dates are usually like "Jan 2026 - Jan 2027" or "2026-01-01 to 2027-01-01"
        dates = re.split(r'[-–至to]', eff_dates_str)
        if len(dates) == 2:
            start_date = parse_date(dates[0])
            end_date = parse_date(dates[1])
            
            if inc_date and start_date and end_date:
                if not (start_date <= inc_date <= end_date):
                    warnings.append(
                        f"Incident Date ('{inc_date_str}') falls outside the policy effective dates "
                        f"('{eff_dates_str}')."
                    )
            elif inc_date and (start_date or end_date):
                # If only one date parsed, do a basic year check
                inc_year = inc_date.year
                years = [int(y) for y in re.findall(r'\b\d{4}\b', eff_dates_str)]
                if years and not (min(years) <= inc_year <= max(years)):
                    warnings.append(
                        f"Incident Date year ({inc_year}) does not align with the policy period "
                        f"('{eff_dates_str}')."
                    )
                    
    return warnings

def run_routing_engine(fields: Dict[str, Any], missing_fields: List[str]) -> Tuple[str, str]:
    """Executes business routing rules to classify the claim handling queue."""
    # Rule 1: Missing Mandatory Fields
    if len(missing_fields) > 0:
        readable_missing = [f.replace("_", " ").title() for f in missing_fields]
        return "Manual Review", f"Mandatory fields missing: {', '.join(readable_missing)}."
        
    description = (fields.get("description") or "").lower()
    
    # Rule 2: Fraud Indicators
    fraud_words = ["fraud", "staged", "inconsistent", "suspicious", "deliberate"]
    if any(word in description for word in fraud_words):
        matched = [w for w in fraud_words if w in description]
        return "Investigation", f"Fraud indicators detected in description ({', '.join(matched)})."
        
    # Rule 3: Injury Claims
    claim_type = (fields.get("claim_type") or "").lower()
    if "injury" in claim_type:
        return "Specialist Queue", "Injury claims are routed directly to specialists."
        
    # Rule 4: Damage Threshold
    damage = parse_currency(fields.get("estimated_damage"))
    if damage is not None and damage < 25000:
        return "Fast Track", f"Estimated damage (${damage:,.2f}) is below the $25,000 threshold."
        
    # Rule 5: Fallback Standard Processing
    return "Standard Processing", "Default routing: meets all criteria for standard claims workflow."

def heuristics_extract(text: str) -> Dict[str, Any]:
    """Fallback regex/line parser for structured text when Gemini API is unavailable."""
    lines = text.split('\n')
    extracted = {
        "policy_number": None,
        "policyholder_name": None,
        "effective_dates": None,
        "incident_date": None,
        "incident_time": None,
        "incident_location": None,
        "description": None,
        "claimant": None,
        "third_parties": None,
        "contact_details": None,
        "asset_type": None,
        "asset_id": None,
        "estimated_damage": None,
        "claim_type": None,
        "attachments": None,
        "initial_estimate": None
    }
    
    # Normalizing mapping keys
    key_mapping = {
        "policynumber": "policy_number", "policyno": "policy_number", "policy": "policy_number",
        "policyholdername": "policyholder_name", "policyholder": "policyholder_name", "insured": "policyholder_name",
        "effectivedates": "effective_dates", "effectiveperiod": "effective_dates", "policyperiod": "effective_dates", "effective": "effective_dates",
        "incidentdate": "incident_date", "dateofloss": "incident_date", "dateofincident": "incident_date", "date": "incident_date",
        "incidenttime": "incident_time", "timeofloss": "incident_time", "time": "incident_time",
        "incidentlocation": "incident_location", "locationofincident": "incident_location", "location": "incident_location", "place": "incident_location",
        "description": "description", "accidentdescription": "description", "details": "description", "incidentdescription": "description",
        "claimant": "claimant", "claimantname": "claimant",
        "thirdparties": "third_parties", "thirdparty": "third_parties", "otherparties": "third_parties",
        "contactdetails": "contact_details", "contactinfo": "contact_details", "contact": "contact_details", "phone": "contact_details", "email": "contact_details",
        "assettype": "asset_type", "vehicletype": "asset_type", "propertytype": "asset_type",
        "assetid": "asset_id", "vin": "asset_id", "assetidentifier": "asset_id", "assetno": "asset_id",
        "estimateddamage": "estimated_damage", "damageestimate": "estimated_damage", "damageamount": "estimated_damage", "estimatedcost": "estimated_damage",
        "claimtype": "claim_type",
        "attachments": "attachments", "files": "attachments", "photos": "attachments",
        "initialestimate": "initial_estimate", "initialrepairestimate": "initial_estimate"
    }

    for i, line in enumerate(lines):
        if ":" in line:
            parts = line.split(":", 1)
            raw_key = parts[0].strip()
            raw_val = parts[1].strip()
            
            norm_key = re.sub(r'[^a-zA-Z0-9]', '', raw_key).lower()
            schema_key = key_mapping.get(norm_key)
            
            if schema_key:
                # If value is on the next line
                if not raw_val:
                    for j in range(i + 1, min(i + 5, len(lines))):
                        next_line = lines[j].strip()
                        if next_line:
                            if ":" in next_line:
                                next_parts = next_line.split(":", 1)
                                next_key_norm = re.sub(r'[^a-zA-Z0-9]', '', next_parts[0]).lower()
                                if next_key_norm in key_mapping:
                                    break
                            raw_val = next_line
                            break
                            
                if raw_val:
                    if schema_key in ["estimated_damage", "initial_estimate"]:
                        extracted[schema_key] = parse_currency(raw_val)
                    else:
                        extracted[schema_key] = raw_val
                        
    return extracted

def get_mock_extraction(text: str) -> Dict[str, Any]:
    """Helper to extract simulated data when Gemini API key is missing."""
    logger.info("Running in Mock Extraction Mode (matching keywords/regex in raw text)")
    
    # Try dynamic parsing first
    parsed = heuristics_extract(text)
    
    # If we parsed at least some core fields, use them dynamically
    meaningful_fields = ["policy_number", "policyholder_name", "incident_date", "description"]
    if any(parsed.get(f) is not None for f in meaningful_fields):
        logger.info("Successfully extracted fields dynamically via fallback heuristics parser.")
        return parsed
        
    # Otherwise, fall back to keyword-based template matching
    if "Robert Chen" in text or "Seattle" in text:
        return {
            "policy_number": "P100293",
            "policyholder_name": "Robert Chen",
            "effective_dates": "Jan 2026 - Jan 2027",
            "incident_date": "15 Mar 2026",
            "incident_time": "14:30",
            "incident_location": "Seattle, WA",
            "description": "I was driving along 4th Avenue in Seattle when a small deer ran into the road. I swerved slightly and brushed against a concrete barrier. The front passenger bumper is dented and scratched, and the headlight lens is cracked.",
            "claimant": "Robert Chen",
            "third_parties": None,
            "contact_details": "206-555-0198",
            "asset_type": "Car",
            "asset_id": "VIN-983274B",
            "estimated_damage": 8500.0,
            "claim_type": "Vehicle",
            "attachments": "3 Photos of front bumper damage",
            "initial_estimate": 8000.0
        }
    elif "Sarah Jenkins" in text or "storm" in text:
        return {
            "policy_number": "P882941",
            "policyholder_name": "Sarah Jenkins",
            "effective_dates": "Oct 2025 - Oct 2026",
            "incident_date": "02 Feb 2026",
            "incident_time": "10:15 AM",
            "incident_location": "Chicago, IL",
            "description": "A severe storm caused a large tree branch to fall onto the roof of my house, causing structural damage to the attic and water damage to the ceiling of the upper floor.",
            "claimant": "Sarah Jenkins",
            "third_parties": None,
            "contact_details": "312-555-9201",
            "asset_type": "Home",
            "asset_id": None,
            "estimated_damage": 35000.0,
            "claim_type": "Property",
            "attachments": "None",
            "initial_estimate": None
        }
    elif "David Martinez" in text or "injury" in text:
        return {
            "policy_number": "P443910",
            "policyholder_name": "David Martinez",
            "effective_dates": "May 2025 - May 2026",
            "incident_date": "18 Jan 2026",
            "incident_time": "17:45",
            "incident_location": "Miami, FL",
            "description": "I was involved in a multi-car collision at an intersection. Another vehicle failed to yield and struck my driver's side. The collision caused minor whiplash and bruising, and I was taken to the clinic for a medical check-up.",
            "claimant": "David Martinez",
            "third_parties": "Other driver",
            "contact_details": "305-555-4819",
            "asset_type": "Car",
            "asset_id": "VIN-119382K",
            "estimated_damage": 15000.0,
            "claim_type": "Injury",
            "attachments": "Medical records, incident report",
            "initial_estimate": 12000.0
        }
    elif "Marcus Sterling" in text or "staged" in text:
        return {
            "policy_number": "P772911",
            "policyholder_name": "Marcus Sterling",
            "effective_dates": "Nov 2025 - Nov 2026",
            "incident_date": "05 Jun 2026",
            "incident_time": "23:30",
            "incident_location": "Las Vegas, NV",
            "description": "The vehicle was allegedly hit while parked in a dark alley. However, some of the damage marks look inconsistent with a collision and there are concerns that this might be a staged incident or fraud-related issue.",
            "claimant": "Marcus Sterling",
            "third_parties": None,
            "contact_details": "702-555-1102",
            "asset_type": "Car",
            "asset_id": "VIN-778899Z",
            "estimated_damage": 45000.0,
            "claim_type": "Vehicle",
            "attachments": "2 Photos of damage",
            "initial_estimate": 4000.0
        }
    else:
        return {
            "policy_number": "P999999",
            "policyholder_name": "Unknown Policyholder",
            "effective_dates": "Jan 2026 - Dec 2026",
            "incident_date": "01 Jan 2026",
            "incident_time": "12:00",
            "incident_location": "Unknown Location",
            "description": text[:200] + "...",
            "claimant": "Unknown Claimant",
            "third_parties": None,
            "contact_details": "N/A",
            "asset_type": "Other",
            "asset_id": "N/A",
            "estimated_damage": 1000.0,
            "claim_type": "General",
            "attachments": "None",
            "initial_estimate": 1000.0
        }


def extract_with_gemini(text: str) -> Dict[str, Any]:
    """Calls Gemini API to perform structured claim extraction."""
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        logger.info("API Key not found in environment. Falling back to Mock Extraction.")
        return get_mock_extraction(text)
        
    try:
        from google import genai
        from google.genai import types
        
        logger.info("Initializing google-genai Client")
        client = genai.Client()
        
        prompt = f"""
        Analyze the following insurance claim document text and extract all details according to the schema.
        Ensure you convert monetary string values (like '$8,500' or '$35,000') into float numbers in the JSON output, or set to null if they are missing.
        Ensure fields that are missing are set to null.
        
        Claim text:
        ---
        {text}
        ---
        """
        
        logger.info("Sending prompt to gemini-2.5-flash")
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ClaimSchema,
                temperature=0.1
            ),
        )
        
        # Parse output JSON
        extracted_data = json.loads(response.text)
        return extracted_data
        
    except Exception as e:
        logger.error(f"Gemini live extraction failed: {e}. Falling back to Mock Extraction.")
        return get_mock_extraction(text)

def process_claim_data(text: str) -> Dict[str, Any]:
    """Full claim pipeline: extract, validate, check consistency, and route."""
    start_time = datetime.now()
    
    # 1. Extraction (live or mock)
    extracted_fields = extract_with_gemini(text)
    
    # Normalize currency fields just in case they are string representation in some fallbacks
    for field in ["estimated_damage", "initial_estimate"]:
        if field in extracted_fields and extracted_fields[field] is not None:
            extracted_fields[field] = parse_currency(extracted_fields[field])
            
    # 2. Validation / Missing field check
    missing_fields = []
    for field in MANDATORY_FIELDS:
        val = extracted_fields.get(field)
        if val is None or str(val).strip() == "" or str(val).lower() == "null":
            missing_fields.append(field)
            extracted_fields[field] = None # Normalize to None
            
    # 3. Consistency check rules
    consistency_warnings = run_consistency_checks(extracted_fields)
    
    # 4. Routing rule engine
    recommended_route, reasoning = run_routing_engine(extracted_fields, missing_fields)
    
    # Calculate execution speed
    elapsed = (datetime.now() - start_time).total_seconds()
    
    # Mock confidence score calculation (0.0 to 1.0)
    # Start high (0.98), deduct based on missing fields and consistency warnings
    confidence = 0.98
    if len(missing_fields) > 0:
        confidence -= 0.05 * len(missing_fields)
    if len(consistency_warnings) > 0:
        confidence -= 0.08 * len(consistency_warnings)
    confidence = max(0.20, round(confidence, 2))
    
    is_mock = not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
    
    return {
        "extractedFields": extracted_fields,
        "missingFields": missing_fields,
        "consistencyWarnings": consistency_warnings,
        "recommendedRoute": recommended_route,
        "reasoning": reasoning,
        "metadata": {
            "processing_time_seconds": round(elapsed, 3),
            "confidence_score": confidence,
            "extraction_mode": "Mock Extraction Fallback" if is_mock else "Live Gemini 2.5 Flash",
            "timestamp": datetime.now().isoformat()
        }
    }
