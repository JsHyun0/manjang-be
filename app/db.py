import os
import time
from typing import Optional

from supabase import Client, create_client

from app.config import require_env

# TTL 기반 싱글턴 캐시: 장기 HTTP/2 세션 이슈 완화 + 성능 유지
_SB_CLIENT: Optional[Client] = None
_SB_CREATED_AT: float = 0.0
_TTL_SECONDS: int = int(os.getenv("SUPABASE_CLIENT_TTL_SECONDS", "300"))  # 기본 5분


def get_supabase() -> Client:
    global _SB_CLIENT, _SB_CREATED_AT
    now = time.time()
    if _SB_CLIENT is None or (now - _SB_CREATED_AT) > _TTL_SECONDS:
        _SB_CLIENT = create_client(
            require_env("SUPABASE_URL"), require_env("SUPABASE_SERVICE_ROLE_KEY")
        )
        _SB_CREATED_AT = now
    return _SB_CLIENT
