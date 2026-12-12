import hashlib
import hmac
import os
import secrets
from typing import Optional, Dict, Any, List
from fastapi import Request, HTTPException, status, Depends
from fastapi.responses import RedirectResponse
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

from app.config import SESSION_SECRET, CSRF_SECRET, SESSION_COOKIE_NAME
from app.database import get_db_connection

# Serializers for secure signed session cookies and CSRF tokens
session_serializer = URLSafeTimedSerializer(SESSION_SECRET, salt="aicte-session-salt")
csrf_serializer = URLSafeTimedSerializer(CSRF_SECRET, salt="aicte-csrf-salt")


def hash_password(password: str) -> str:
    """Hashes a password using PBKDF2-HMAC-SHA256 with a unique random salt."""
    salt = secrets.token_hex(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000)
    return f"{salt}:{key.hex()}"


def verify_password(password: str, hashed_value: str) -> bool:
    """Verifies a plain password against the stored salt:hash string."""
    try:
        salt, key_hex = hashed_value.split(":")
        test_key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000)
        return hmac.compare_digest(test_key.hex(), key_hex)
    except Exception:
        return False


def create_session_cookie(user_data: Dict[str, Any]) -> str:
    """Encodes and cryptographically signs session data."""
    return session_serializer.dumps(user_data)


def parse_session_cookie(cookie_str: Optional[str], max_age: int = 86400) -> Optional[Dict[str, Any]]:
    """Decodes and verifies signed session cookie. Returns None on tampering or expiry."""
    if not cookie_str:
        return None
    try:
        data = session_serializer.loads(cookie_str, max_age=max_age)
        return data
    except (BadSignature, SignatureExpired):
        return None


def generate_csrf_token(session_id: str) -> str:
    """Generates a signed CSRF token tied to the user's session identifier."""
    return csrf_serializer.dumps({"sid": session_id})


def validate_csrf_token(token: Optional[str], session_id: str, max_age: int = 7200) -> bool:
    """Validates that a submitted CSRF token matches the active session."""
    if not token:
        return False
    try:
        data = csrf_serializer.loads(token, max_age=max_age)
        return data.get("sid") == session_id
    except Exception:
        return False


def get_current_user(request: Request) -> Optional[Dict[str, Any]]:
    """Extracts and verifies the signed session from incoming request cookies."""
    cookie_val = request.cookies.get(SESSION_COOKIE_NAME)
    session_data = parse_session_cookie(cookie_val)
    if not session_data or "user_id" not in session_data:
        return None

    # Retrieve user and institution name
    conn = get_db_connection()
    try:
        row = conn.execute(
            """
            SELECT u.id, u.email, u.name, u.role, u.institution_id, i.name as institution_name
            FROM users u
            LEFT JOIN institutions i ON u.institution_id = i.id
            WHERE u.id = ?
            """,
            (session_data["user_id"],)
        ).fetchone()

        if not row:
            return None
        return dict(row)
    finally:
        conn.close()


def require_authenticated_user(request: Request) -> Dict[str, Any]:
    """Dependency enforcing that the request must have an active session."""
    user = get_current_user(request)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_303_SEE_OTHER,
            headers={"Location": "/auth/sign-in"}
        )
    return user


def require_role(allowed_roles: List[str]):
    """Returns a dependency function verifying that the user holds one of the allowed roles."""
    def role_checker(request: Request) -> Dict[str, Any]:
        user = get_current_user(request)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_303_SEE_OTHER,
                headers={"Location": "/auth/sign-in"}
            )
        if user["role"] not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to view this page."
            )
        return user
    return role_checker


def get_institution_scope(user: Dict[str, Any]) -> str:
    """Ensures institution queries are scoped exclusively to the signed-in institution's ID."""
    if user["role"] != "institution" or not user.get("institution_id"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Institution identity required for this query."
        )
    return user["institution_id"]


def seed_demo_accounts():
    """Seeds baseline demo accounts for institution, officer, and director roles."""
    conn = get_db_connection()
    try:
        # 1. Apex Institute Demo
        conn.execute(
            """
            INSERT OR IGNORE INTO institutions (id, aicte_code, name, state, region, institution_type)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("inst_apex", "1-DEMO-001", "Apex Institute of Technology", "Delhi", "Northern", "Engineering and Technology")
        )

        pw = hash_password("Password@123")

        # 2. Institution User
        conn.execute(
            """
            INSERT OR IGNORE INTO users (id, email, name, role, institution_id, pw_hash)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("user_inst_apex", "institution@demo.aicte.gov.in", "Admissions Officer (Apex)", "institution", "inst_apex", pw)
        )

        # 3. Officer User
        conn.execute(
            """
            INSERT OR IGNORE INTO users (id, email, name, role, institution_id, pw_hash)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("user_officer_demo", "officer@demo.aicte.gov.in", "Priya Sharma (Scrutiny Officer)", "officer", None, pw)
        )

        # 4. Director User
        conn.execute(
            """
            INSERT OR IGNORE INTO users (id, email, name, role, institution_id, pw_hash)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("user_director_demo", "director@demo.aicte.gov.in", "Dr. Rajesh Varma (Executive Director)", "director", None, pw)
        )

        conn.commit()
    finally:
        conn.close()

