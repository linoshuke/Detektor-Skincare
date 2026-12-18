from __future__ import annotations

from pathlib import Path

# Single source of truth: app.config already loads backend/.env via
# pydantic-settings. Importing it here fixes the old bug where agent constants
# were read from os.environ before load_dotenv() ran.
from app.config import get_settings

BACKEND_DIR = Path(__file__).resolve().parents[1]

_settings = get_settings()

DATA_DIR = Path(_settings.data_dir)
MODELS_DIR = Path(_settings.models_dir)
LOGS_DIR = Path(_settings.logs_dir)

CACHE_DB_PATH = Path(_settings.cache_db_path)
LLM_USAGE_DB_PATH = Path(_settings.llm_usage_db_path)

# External APIs
OBF_BASE_URL = _settings.obf_base_url
USER_AGENT = _settings.user_agent
HALAL_API_BASE = _settings.halal_api_base
HALAL_API_KEY = _settings.halal_api_key

# Performance
OBF_TIMEOUT_S = _settings.obf_timeout_s
HALAL_TIMEOUT_S = _settings.halal_timeout_s
HTTP_RETRIES = _settings.http_retries
REQUEST_BUDGET_S = _settings.request_budget_s
