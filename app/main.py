import os
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse

from app.config import BASE_DIR, APAAR_HMAC_KEY
from app.database import init_db
from app.auth import seed_demo_accounts, get_current_user
from app.catalog import seed_message_catalog
from app.rules import seed_rules
from app.gateway import seed_mock_gateway
from app.synthetic_db import seed_institutions_and_programs
from app.routes.auth_routes import router as auth_router
from app.routes.public_routes import router as public_router
from app.routes.institution_routes import router as institution_router
from app.routes.officer_routes import router as officer_router
from app.routes.director_routes import router as director_router
from app.templating import render_template

# Validate environment key immediately on load
if not APAAR_HMAC_KEY or len(APAAR_HMAC_KEY.strip()) == 0:
    sys.stderr.write("CRITICAL: Refusing to start because APAAR_HMAC_KEY is missing or empty.\n")
    if os.environ.get("PYTEST_CURRENT_TEST") is None and "pytest" not in sys.modules:
        sys.exit(1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_institutions_and_programs()
    seed_demo_accounts()
    seed_message_catalog()
    seed_rules()
    seed_mock_gateway()
    yield


app = FastAPI(
    title="AICTE Student Admission Verification Portal",
    docs_url=None,  # No Swagger UI exposed to avoid exposing endpoints/internal schemas
    redoc_url=None,
    lifespan=lifespan
)

# Mount static files
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "app" / "static")), name="static")

# Include Routers
app.include_router(public_router)
app.include_router(auth_router)
app.include_router(institution_router)
app.include_router(officer_router)
app.include_router(director_router)


@app.exception_handler(404)
async def custom_404_handler(request: Request, exc):
    user = get_current_user(request)
    return render_template(
        request,
        "base.html",
        {
            "user": user,
            "current_lang": "en"
        },
        status_code=404
    )
