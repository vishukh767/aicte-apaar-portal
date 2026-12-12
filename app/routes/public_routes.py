from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.auth import get_current_user
from app.templating import render_template

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
async def home_page(request: Request):
    user = get_current_user(request)
    return render_template(
        request,
        "home.html",
        {
            "user": user,
            "current_lang": request.query_params.get("lang", "en"),
            "nav_active": "home"
        }
    )


@router.get("/help", response_class=HTMLResponse)
async def help_page(request: Request):
    user = get_current_user(request)
    return render_template(
        request,
        "help.html",
        {
            "user": user,
            "current_lang": request.query_params.get("lang", "en"),
            "nav_active": "help"
        }
    )
