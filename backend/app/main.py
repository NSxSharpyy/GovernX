"""Main FastAPI application for the GovernX Backend API."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_redoc_html
from fastapi.responses import HTMLResponse

from app.api.dashboard import router as dashboard_router
from app.api.drift import router as drift_router
from app.api.gaps import router as gaps_router
from app.api.history import router as history_router
from app.api.ingest import router as ingest_router
from app.core.config import settings
from app.models.schemas import HealthResponse


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Backend API for GovernX, an automated NIST CSF 2.0 "
        "Compliance and Risk Quantification Engine."
    ),
    redoc_url=None,
)


# Fixed ReDoc version to avoid incompatible moving release tags.
REDOC_JS_URL = (
    "https://cdn.jsdelivr.net/npm/"
    "redoc@2.1.5/bundles/redoc.standalone.js"
)


# Allow cross-origin requests from approved frontend origins.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Register versioned ingestion endpoints.
app.include_router(
    ingest_router,
    prefix=settings.API_PREFIX,
)



# Register versioned dashboard endpoints.
app.include_router(
    dashboard_router,
    prefix=settings.API_PREFIX,
)


# Register versioned historical snapshot endpoints.
app.include_router(
    history_router,
    prefix=settings.API_PREFIX,
)


# Register versioned configuration drift endpoints.
app.include_router(
    drift_router,
    prefix=settings.API_PREFIX,
)


# Register versioned maturity gap analysis endpoints.
app.include_router(
    gaps_router,
    prefix=settings.API_PREFIX,
)


@app.get(
    "/",
    tags=["General"],
    summary="Backend welcome endpoint",
)
def root() -> dict[str, str]:
    """Return a welcome message for the GovernX Backend API."""
    return {
        "message": f"Welcome to the {settings.APP_NAME}"
    }


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["Health"],
    summary="Backend health check",
)
def health_check() -> HealthResponse:
    """Confirm that the backend application is responding."""
    return HealthResponse(
        status="ok",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
    )


@app.get(
    "/redoc",
    include_in_schema=False,
    response_class=HTMLResponse,
)
def custom_redoc() -> HTMLResponse:
    """Serve ReDoc using a fixed JavaScript version."""
    return get_redoc_html(
        openapi_url=app.openapi_url,
        title=f"{settings.APP_NAME} - ReDoc",
        redoc_js_url=REDOC_JS_URL,
        with_google_fonts=False,
    )
