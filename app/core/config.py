from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # ── App ──
    PROJECT_NAME: str = "Daresni API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    DEBUG: bool = True
    MAINTENANCE_MODE: bool = False  # Pre-launch toggle

    # ── Security ──
    SECRET_KEY: str = "daresni-super-secret-key-change-in-production-2026"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    APP_ENV: str = "development"

    # ── Database ──
    DATABASE_URL: str = "sqlite+aiosqlite:///./daresni.db"
    
    # In production, this will be overridden by the DATABASE_URL environment variable
    # SQLite URL format: sqlite+aiosqlite:///./daresni.db
    # Postgres URL format: postgresql+asyncpg://user:password@host/dbname

    # ── AI ──
    OPENAI_API_KEY: Optional[str] = None
    ANTHROPIC_API_KEY: Optional[str] = None

    # ── Payment ──
    PAYMOB_API_KEY: Optional[str] = None
    PAYMOB_INTEGRATION_ID: Optional[str] = None

    # ── CORS ──
    ALLOWED_ORIGINS: list = ["http://localhost:3000", "http://127.0.0.1:3000"]
    CORS_ORIGINS: list = ALLOWED_ORIGINS

    # ── Rate limit ──
    RATE_LIMIT_POINTS_PER_MINUTE: int = 120

    class Config:
        env_file = ".env"
        case_sensitive = True

    def __repr__(self):
        return f"<Settings app_env={self.APP_ENV} db={self.DATABASE_URL} debug={self.DEBUG}>"


settings = Settings()
