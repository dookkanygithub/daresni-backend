import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from jose import JWTError, jwt
from datetime import datetime, timezone
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.db.session import create_tables, engine
from app.api.v1.auth_teachers import router as auth_teachers_router
from app.api.v1.lessons_quizzes import router as lessons_quizzes_router
from app.api.v1.payments import router as payments_router
from app.models.lesson import SubscriptionPlan


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create database tables on startup and seed minimum data."""
    await create_tables()
    # Seed default subscription plans if missing
    from sqlalchemy import text
    async with engine.begin() as conn:
        result = await conn.execute(text("SELECT COUNT(*) FROM subscription_plans"))
        count = result.scalar_one() if result else 0
        if count == 0:
            await conn.execute(text("INSERT INTO subscription_plans (name, description, price, period_days) VALUES (:name,:description,:price,:period_days)"),
                {"name": "شهري", "description": "خطة شهرية", "price": 299.0, "period_days": 30})
            await conn.execute(text("INSERT INTO subscription_plans (name, description, price, period_days) VALUES (:name,:description,:price,:period_days)"),
                {"name": "ربع سنوي", "description": "خطة 3 أشهر", "price": 799.0, "period_days": 90})
            await conn.execute(text("INSERT INTO subscription_plans (name, description, price, period_days) VALUES (:name,:description,:price,:period_days)"),
                {"name": "سنوي", "description": "خطة سنوية", "price": 2799.0, "period_days": 365})

    print("Database tables created successfully!")
    print("Daresni API is running!")
    yield
    print("Daresni API shutting down...")


if settings.SECRET_KEY == "daresni-super-secret-key-change-in-production-2026":
    print("WARNING: SECRET_KEY is using default value. Set SECRET_KEY in .env for production.")

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=(
        "منصة درّسني — API للمنصة التعليمية المصرية "
        "التي تمكّن المدرسين من تقديم الدروس أونلاين"
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ──
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Trusted hosts (secure CORS / host checks) ──
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["*"],
)

# ── Rate limiting middleware (in-memory sliding window; dev only) ──
rate_limit_state = {}

class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if settings.APP_ENV == "production":
            identity = request.client.host if request.client else "anonymous"
            window = 60
            now_ts = int(datetime.now(timezone.utc).timestamp())
            bucket = rate_limit_state.get(identity, [])
            bucket = [t for t in bucket if t > now_ts - window]
            if len(bucket) >= settings.RATE_LIMIT_POINTS_PER_MINUTE:
                return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})
            bucket.append(now_ts)
            rate_limit_state[identity] = bucket

        return await call_next(request)

app.add_middleware(RateLimitMiddleware)

@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    return response

@app.middleware("http")
async def csrf_protection(request: Request, call_next):
    if settings.APP_ENV == "production" and request.method in ("POST", "PUT", "PATCH", "DELETE"):
        csrf_token = request.headers.get("x-csrf-token")
        if csrf_token != "secure_token_please_change":
            if not request.url.path.startswith(("/api/v1/auth/login", "/api/v1/auth/register")):
                return JSONResponse(status_code=403, content={"detail": "CSRF token missing or invalid."})
    return await call_next(request)

# ── Maintenance Mode Middleware ──
@app.middleware("http")
async def check_maintenance_mode(request: Request, call_next):
    if settings.MAINTENANCE_MODE:
        # Allow open routes and auth so admin can login
        if request.url.path.startswith(("/docs", "/openapi.json", "/api/v1/auth", "/health")):
            return await call_next(request)

        # Check JWT for admin role
        auth_header = request.headers.get("Authorization")
        is_admin = False
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1]
            try:
                payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
                if payload.get("role") == "admin":
                    is_admin = True
            except JWTError:
                pass
        
        if not is_admin:
            return JSONResponse(
                status_code=503,
                content={"detail": "المنصة تحت الصيانة واللمسات الأخيرة حالياً. نعود قريباً."}
            )
            
    return await call_next(request)

# ── Routes ──
app.include_router(auth_teachers_router, prefix=settings.API_V1_STR)
app.include_router(lessons_quizzes_router, prefix=settings.API_V1_STR)
app.include_router(payments_router, prefix=settings.API_V1_STR)


@app.exception_handler(IntegrityError)
async def sqlalchemy_integrity_exception_handler(request: Request, exc: IntegrityError):
    return JSONResponse(
        status_code=400,
        content={"detail": "خطأ في البيانات المرسلة. ربما البريد أو الهاتف مسجل مسبقاً."},
    )


@app.get("/", tags=["Health"])
async def root():
    return {
        "name": "Daresni API",
        "version": settings.VERSION,
        "status": "active",
        "message": "مرحباً بك في منصة درّسني 🎓",
    }


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8888, reload=True)
