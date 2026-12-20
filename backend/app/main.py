import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.v1.users import router as users_router
from app.api.v1 import profile, resumes
from app.api.v1.jobs import router as jobs_router
from app.api.v1.applications import router as applications_router
from app.services.application_tasks import reset_interrupted_tasks
from app.services.browser.worker import shutdown_browser_worker

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        reset_interrupted_tasks()
    except Exception:
        logger.warning("Could not reset interrupted tasks.", exc_info=True)

    yield

    shutdown_browser_worker()


app = FastAPI(
    lifespan=lifespan,
    title=settings.app_name,
    description="An open-source job application automation platform.",
    version=settings.app_version,
    debug=settings.debug,
)

# Frontend origins allowed to call the API (token goes in the
# Authorization header, so cookies/credentials are not needed)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routers
app.include_router(
    users_router,
    prefix="/api/v1",
)

app.include_router(profile.router, prefix="/api/v1")

app.include_router(resumes.router, prefix="/api/v1")
app.include_router(jobs_router, prefix="/api/v1")

app.include_router(
    applications_router,
    prefix="/api/v1",
)


@app.get("/")
async def root():
    return {
        "message": "Welcome to Vently API",
        "status": "running",
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
    }