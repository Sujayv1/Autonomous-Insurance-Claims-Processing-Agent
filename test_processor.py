import os
import sys
from claim_processor import process_claim_data, load_document

# Add local directory to path just in case
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def run_tests():
    print("==================================================")
    print("Running Automated Tests for Insurance Claims Agent")
    print("==================================================")
    
    samples_dir = "sample_documents"
    
    test_cases = [
        {
            "file": "claim1_fast_track.txt",
            "expected_route": "Fast Track",
            "desc": "Complete vehicle claim, damage < $25k"
        },
        {
            "file": "claim2_manual_review.txt",
            "expected_route": "Manual Review",
            "desc": "Missing asset_id and initial_estimate"
        },
        {
            "file": "claim3_specialist.txt",
            "expected_route": "Specialist Queue",
            "desc": "Injury claim"
        },
        {
            "file": "claim4_investigation.txt",
            "expected_route": "Investigation",
            "desc": "Claim description contains fraud keywords"
        }
    ]
    
    success = True
    for tc in test_cases:
        path = os.path.join(samples_dir, tc["file"])
        print(f"\n[TEST CASE] {tc['desc']} ({tc['file']})")
        
        if not os.path.exists(path):
            print(f"  FAILED: Sample file {path} does not exist.")
            success = False
            continue
            
        try:
            # 1. Load document
            text = load_document(path)
            
            # 2. Process claim
            res = process_claim_data(text)
            
            route = res["recommendedRoute"]
            reason = res["reasoning"]
            warnings = res["consistencyWarnings"]
            missing = res["missingFields"]
            metadata = res["metadata"]
            
            print(f"  Extracted policy: {res['extractedFields'].get('policy_number')} ({res['extractedFields'].get('policyholder_name')})")
            print(f"  Claim type: {res['extractedFields'].get('claim_type')}, Damage: ${res['extractedFields'].get('estimated_damage')}")
            print(f"  Missing fields: {missing}")
            print(f"  Consistency warnings: {warnings}")
            print(f"  Metadata: {metadata}")
            print(f"  Recommended Route: {route}")
            print(f"  Reasoning: {reason}")
            
            if route == tc["expected_route"]:
                print(f"  => PASS: Route matches expected '{tc['expected_route']}'")
            else:
                print(f"  => FAIL: Expected route '{tc['expected_route']}', but got '{route}'")
                success = False
                
            # Extra checks
            if tc["file"] == "claim4_investigation.txt":
                # Expect estimate mismatch warning
                if any("exceeds the 20% limit" in w for w in warnings):
                    print("  => PASS: Initial estimate inconsistency correctly flagged!")
                else:
                    print("  => FAIL: Expected estimate inconsistency warning but none was generated.")
                    success = False
                    
            if tc["file"] == "claim2_manual_review.txt":
                # Expect missing fields
                if "asset_id" in missing and "initial_estimate" in missing:
                    print("  => PASS: Missing fields correctly identified!")
                else:
                    print(f"  => FAIL: Missing fields {missing} did not contain asset_id and initial_estimate.")
                    success = False
                    
        except Exception as e:
            print(f"  ERROR running test case: {e}")
            success = False
            
    print("\n==================================================")
    if success:
        print("ALL TESTS PASSED SUCCESSFULLY!")
        print("==================================================")
        sys.exit(0)
    else:
        print("SOME TESTS FAILED. CHECK LOGS ABOVE.")
        print("==================================================")
        sys.exit(1)

if __name__ == "__main__":
    run_tests()
