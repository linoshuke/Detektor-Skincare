from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BASE_DIR / ".env",),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Detektor Skincare API"
    environment: str = "production"
    api_prefix: str = "/api/v1"

    # Data/model paths (default relative to backend/)
    data_dir: Path = Field(default=BASE_DIR / "data")
    models_dir: Path = Field(default=BASE_DIR / "models")
    logs_dir: Path = Field(default=BASE_DIR / "logs")
    cache_db_path: Path = Field(default=BASE_DIR / "data" / "cache" / "http_cache.db")
    llm_usage_db_path: Path = Field(default=BASE_DIR / "data" / "cache" / "llm_usage.db")
    ocr_upload_dir: Path = Field(default=BASE_DIR / "data" / "ocr_uploads")
    ocr_tesseract_cmd: str = ""
    ocr_language: str = "eng"
    ocr_timeout_s: float = 20.0
    ocr_max_upload_bytes: int = 8 * 1024 * 1024
    ocr_max_pixels: int = 20_000_000

    # External APIs
    obf_base_url: str = "https://world.openbeautyfacts.org"
    user_agent: str = "DetektorSkincare/0.1 (contact: you@example.com)"
    halal_api_base: str = "https://api.ahmadsanusi.com"
    halal_api_key: str = ""

    # Database
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/detektor_skincare"

    # Auth (Firebase)
    firebase_project_id: str = ""
    firebase_service_account_json: str = ""
    google_application_credentials: str = ""
    firebase_auth_emulator_host: str = ""
    firebase_check_revoked: bool = False
    auth_require_verified_email: bool = False
    auth_required: bool = True
    allow_dev_auth: bool = False

    # Performance / safety
    request_timeout_s: float = 15.0
    obf_timeout_s: float = 8.0
    halal_timeout_s: float = 8.0
    http_retries: int = 1
    request_budget_s: float = 15.0
    max_inflight_per_user: int = 2
    max_inflight_global: int = 16

    # Rate limits
    rate_limit_general_per_minute: int = 120
    rate_limit_run_per_minute: int = 6
    rate_limit_run_per_hour: int = 30
    rate_limit_run_per_day: int = 100
    rate_limit_admin_llm_per_minute: int = 20

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def is_dev(self) -> bool:
        return self.environment.lower() in {"dev", "local", "test"}

    def validate_security(self) -> None:
        """Fail fast on auth settings that would silently open production."""
        if self.is_dev():
            return
        if not self.auth_required:
            raise RuntimeError("AUTH_REQUIRED=false is only allowed in dev/local/test")
        if self.allow_dev_auth:
            raise RuntimeError("ALLOW_DEV_AUTH=true is only allowed in dev/local/test")
        if self.firebase_auth_emulator_host:
            raise RuntimeError("FIREBASE_AUTH_EMULATOR_HOST is only allowed in dev/local/test")
        if not (
            self.firebase_project_id
            or self.firebase_service_account_json
            or self.google_application_credentials
        ):
            raise RuntimeError("Firebase configuration is required outside dev/local/test")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
