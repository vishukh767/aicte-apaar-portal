from typing import Any, Dict, Optional
from fastapi import Request
from fastapi.templating import Jinja2Templates
from app.config import BASE_DIR
from app.i18n import translate

templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))
templates.env.filters["t"] = translate


def render_template(
    request: Request,
    template_name: str,
    context: Optional[Dict[str, Any]] = None,
    status_code: int = 200
):
    """Renders a Jinja2 template with request and context, compatible with modern Starlette."""
    ctx = dict(context or {})
    ctx["request"] = request
    # Detect language from query params if not explicitly in context
    if "current_lang" not in ctx or not ctx["current_lang"]:
        ctx["current_lang"] = request.query_params.get("lang", "en")
    return templates.TemplateResponse(
        request=request,
        name=template_name,
        context=ctx,
        status_code=status_code
    )

