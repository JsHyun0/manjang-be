from supabase import create_client, Client

from dotenv import load_dotenv
import os
import time
from typing import Optional

from app.config import SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, require_env

load_dotenv()

# TTL 기반 싱글턴 캐시: 장기 HTTP/2 세션 이슈 완화 + 성능 유지
_SB_CLIENT: Optional[Client] = None
_SB_CREATED_AT: float = 0.0
_TTL_SECONDS: int = int(os.getenv("SUPABASE_CLIENT_TTL_SECONDS", "300"))  # 기본 5분


def _create_client() -> Client:
    url = SUPABASE_URL or require_env("SUPABASE_URL")
    key = SUPABASE_SERVICE_ROLE_KEY or require_env("SUPABASE_SERVICE_ROLE_KEY")
    return create_client(url, key)


def get_supabase() -> Client:
    global _SB_CLIENT, _SB_CREATED_AT
    now = time.time()
    if _SB_CLIENT is None or (now - _SB_CREATED_AT) > _TTL_SECONDS:
        _SB_CLIENT = _create_client()
        _SB_CREATED_AT = now
    return _SB_CLIENT
