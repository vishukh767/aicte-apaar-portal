"""
Mock APAAR Gateway Module (SIMULATED SERVICE FOR PROTOTYPE DEMONSTRATION ONLY)
================================================================================
CRITICAL NOTICE: This module is a MOCK implementation designed solely for offline
hackathon prototype evaluation. It DOES NOT connect to the Ministry of Education,
National Academic Depository (NAD), DigiLocker, or UIDAI. No real APAAR or Aadhaar
data is ever accessed or processed.
"""

import csv
import json
from pathlib import Path
from typing import Dict, Any, Optional
from app.config import BASE_DIR

# In-memory registry of synthetic APAAR identities and injected failure IDs
_MOCK_REGISTRY: Dict[str, Dict[str, Any]] = {}
_INJECTED_FAILURES: set = set()
_GLOBAL_FAILURE_SIMULATION: bool = False


def seed_mock_gateway():
    """Seeds the mock sovereign gateway registry from synthetic demo datasets."""
    global _MOCK_REGISTRY, _INJECTED_FAILURES
    demo_csv = BASE_DIR / "data" / "synthetic" / "apex_admissions.csv"
    if demo_csv.exists():
        try:
            with open(demo_csv, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for r in reader:
                    aid = (r.get("apaar_id") or "").strip()
                    name = (r.get("full_name") or "").strip()
                    byear = int(r["birth_year"]) if r.get("birth_year") and r["birth_year"].isdigit() else 2005
                    if aid and not aid.startswith("INVALID") and aid != "999901":
                        register_mock_identity(aid, name, byear, "active")
        except Exception:
            pass

    gt_file = BASE_DIR / "data" / "synthetic" / "ground_truth.json"
    if gt_file.exists():
        try:
            with open(gt_file, "r", encoding="utf-8") as f:
                gt = json.load(f)
                for gf in gt.get("gateway_failures", []):
                    inject_failure(gf.get("apaar_id", ""))
        except Exception:
            pass


def reset_mock_gateway():
    """Resets the mock gateway state."""
    global _MOCK_REGISTRY, _INJECTED_FAILURES, _GLOBAL_FAILURE_SIMULATION
    _MOCK_REGISTRY.clear()
    _INJECTED_FAILURES.clear()
    _GLOBAL_FAILURE_SIMULATION = False


def register_mock_identity(apaar_id: str, name: str, birth_year: int, status: str = "active"):
    """Registers a synthetic student identity into the mock gateway registry."""
    _MOCK_REGISTRY[apaar_id.strip()] = {
        "exists": True,
        "status": status,
        "name": name,
        "birth_year": birth_year
    }


def inject_failure(apaar_id: str):
    """Configures the mock gateway to simulate a service timeout or error for a specific ID."""
    _INJECTED_FAILURES.add(apaar_id.strip())


def set_global_failure(enabled: bool):
    """Toggles global mock gateway downtime simulation."""
    global _GLOBAL_FAILURE_SIMULATION
    _GLOBAL_FAILURE_SIMULATION = enabled


def lookup(apaar_id: Optional[str]) -> Dict[str, Any]:
    """
    Mock lookup function mirroring the interface of the sovereign APAAR gateway.
    Returns:
        dict: {
            "success": bool (whether gateway call succeeded),
            "exists": bool,
            "status": str ("active", "suspended", "not_found"),
            "name": Optional[str],
            "birth_year": Optional[int]
        }
    """
    if _GLOBAL_FAILURE_SIMULATION:
        return {"success": False, "exists": False, "status": "error", "name": None, "birth_year": None}

    if not apaar_id:
        return {"success": True, "exists": False, "status": "not_found", "name": None, "birth_year": None}

    clean_id = apaar_id.strip()

    # Injected service failure test case
    if clean_id in _INJECTED_FAILURES:
        return {"success": False, "exists": False, "status": "error", "name": None, "birth_year": None}

    # Query registry
    if clean_id in _MOCK_REGISTRY:
        record = _MOCK_REGISTRY[clean_id]
        return {
            "success": True,
            "exists": True,
            "status": record["status"],
            "name": record["name"],
            "birth_year": record["birth_year"]
        }

    # Unknown ID in mock gateway
    return {"success": True, "exists": False, "status": "not_found", "name": None, "birth_year": None}
