"""HTML view routes and authenticated dashboard rendering."""
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.core.constants import (
    ADMIN_ROLE,
    API_FIELDS,
    CATEGORY_DESCRIPTIONS,
    CATEGORY_IDS,
    CATEGORY_TEXT,
    DEFAULT_CATEGORY,
    READING_COPY,
)
from app.domain.core import signed_in_user, templates
from app.domain.spreads import get_spread_options

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
async def home(request: Request):
    user = signed_in_user(request)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "user": user,
            "admin_role": ADMIN_ROLE,
            "api_fields": API_FIELDS,
            "category_ids": CATEGORY_IDS,
            "category_descriptions": CATEGORY_DESCRIPTIONS,
            "category_text": CATEGORY_TEXT,
            "default_category": DEFAULT_CATEGORY,
            "reading_copy": READING_COPY,
            "spreads": get_spread_options(),
        },
    )
