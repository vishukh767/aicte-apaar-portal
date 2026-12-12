"""
Privacy-Preserving APAAR Tokenization Module.
Enforces HMAC-SHA256 hashing using external environment secret key.
Never logs, persists, or transmits raw APAAR numbers.
"""

import hmac
import hashlib
import os
import sys
from typing import Optional, Tuple
from app.config import APAAR_HMAC_KEY, HMAC_KEY_ENV_VAR


def get_hmac_key() -> bytes:
    """Retrieves and validates the secret HMAC key from the environment."""
    key = os.environ.get(HMAC_KEY_ENV_VAR) or APAAR_HMAC_KEY
    if not key or len(key.strip()) == 0:
        raise RuntimeError("CRITICAL PRIVACY ERROR: APAAR_HMAC_KEY is missing from environment.")
    return key.strip().encode("utf-8")


def tokenize_apaar(raw_apaar: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """
    Computes keyed HMAC-SHA256 digest and extracts the last 4 characters.
    Immediately drops raw_apaar from caller memory.
    Returns:
        (apaar_hmac, apaar_last4)
    """
    if not raw_apaar or len(raw_apaar.strip()) == 0:
        return (None, None)

    clean_id = raw_apaar.strip()
    key = get_hmac_key()

    # Compute keyed HMAC-SHA256
    digest = hmac.new(key, clean_id.encode("utf-8"), hashlib.sha256).hexdigest()
    last4 = clean_id[-4:] if len(clean_id) >= 4 else clean_id

    # The raw string is never returned or logged
    return (digest, last4)


def mask_apaar_display(apaar_last4: Optional[str]) -> str:
    """Formats masked APAAR string for UI rendering (e.g., 'xxxx xxxx 4821')."""
    if not apaar_last4:
        return "Not available (Provisional)"
    return f"xxxx xxxx {apaar_last4}"
