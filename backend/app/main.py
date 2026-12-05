from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.middleware import RateLimiterMiddleware, SecurityHeadersMiddleware
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.services.photo_db import seed_default_photos
from app.api.v1.documents import router as documents_router
from app.api.v1.screening import router as screening_router
from app.api.v1.face import router as face_router
from app.api.v1.integrity import router as integrity_router
from app.api.v1.cases import router as cases_router
from app.api.v1.auth import router as auth_router
from app.api.v1.reports import router as reports_router
from app.api.v1.demo import router as demo_router
from app.api.v1.reference_profiles import router as reference_profiles_router
from app.api.v1.dataset import router as dataset_router
from app.api.v1.identities import router as identities_router
from app.api.v1.photos import router as photos_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure database tables exist on startup
    try:
        Base.metadata.create_all(bind=engine)
        from sqlalchemy import inspect, text
        insp = inspect(engine)
        if "photo_database_records" in insp.get_table_names():
            cols = {c["name"] for c in insp.get_columns("photo_database_records")}
            if "image_data" not in cols:
                col_type = "BYTEA" if "postgres" in str(engine.url) else "BLOB"
                with engine.begin() as conn:
                    conn.execute(text(f"ALTER TABLE photo_database_records ADD COLUMN image_data {col_type}"))
        with SessionLocal() as db:
            seed_default_photos(db)
    except Exception:
        pass
    yield


class HealthResponse(BaseModel):
    status: str
    service: str


settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimiterMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With", "X-Test-Bypass-Rate-Limit"],
)


app.include_router(documents_router, prefix=settings.api_v1_prefix)
app.include_router(screening_router, prefix=settings.api_v1_prefix)
app.include_router(face_router, prefix=settings.api_v1_prefix)
app.include_router(integrity_router, prefix=settings.api_v1_prefix)
app.include_router(cases_router, prefix=settings.api_v1_prefix)
app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(reports_router, prefix=settings.api_v1_prefix)
app.include_router(demo_router, prefix=settings.api_v1_prefix)
app.include_router(reference_profiles_router, prefix=settings.api_v1_prefix)
app.include_router(dataset_router, prefix=settings.api_v1_prefix)
app.include_router(identities_router, prefix=settings.api_v1_prefix)
app.include_router(photos_router, prefix=settings.api_v1_prefix)



@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content={"detail": f"The screening service could not complete the request: {exc}"})


@app.exception_handler(RequestValidationError)
async def request_validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"detail": "The request could not be validated.", "errors": exc.errors()},
    )


@app.get(f"{settings.api_v1_prefix}/health", response_model=HealthResponse, tags=["health"])
async def health_check() -> HealthResponse:
    return HealthResponse(status="ok", service="identity-screening-api")