## Manjang Backend (FastAPI + Supabase)

FastAPI 기반의 백엔드 서비스로, Supabase(PostgreSQL)와 연동되어 `manjang-vue` 프론트엔드에서 사용하는 토론 기록(Records)과 동아리방 예약(Reservations) API를 제공합니다.

### 사전 준비
- Python 3.10+
- Supabase 프로젝트 (URL, Service Role Key 필요)
- `.env` 파일 작성 (아래 참고)

### 환경 변수 (.env)
`.env.example`를 참고하여 프로젝트 루트(`manjang-be/`)에 `.env`를 생성하세요.

```
SUPABASE_URL=your_supabase_url
SUPABASE_SERVICE_ROLE_KEY=your_supabase_service_role_key
ALLOWED_ORIGINS=http://localhost:5173
```

### 설치 및 실행
Conda 환경을 사용하신다면 활성화 후 진행하세요.

```bash
conda activate ai
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 로컬 통합 실행 (프론트 + 백엔드)
프로젝트 루트(`/Users/hyeonjiseung/dev/manjang`)에서 아래 명령을 실행하면
백엔드(8000)와 프론트(5173)가 동시에 실행됩니다.

```bash
./dev-local.sh
```

기본적으로 프론트는 `http://127.0.0.1:8000` 백엔드를 바라봅니다.

서버가 실행되면:
- API Docs: `http://localhost:8000/docs`
- OpenAPI: `http://localhost:8000/openapi.json`

### 데이터베이스 스키마
Supabase의 SQL Editor에서 `sql/schema.sql` 내용을 실행하여 테이블을 생성하세요.

### API 개요
- Health: `GET /health`
- Reservations
  - `GET /reservations` (옵션: `date=YYYY-MM-DD` 또는 `start`/`end`)
  - `POST /reservations`, `PATCH /reservations/{id}`, `DELETE /reservations/{id}` (로그인 필요)
- Members: `POST /members/sync`, `GET /members`, `POST /members/{id}/reset-password` (관리자), `GET /members/me/debates`, `GET /members/stats`
- Auth: `POST /auth/login-lookup`, `POST /auth/change-password`

토론(`debates`)은 프론트가 Supabase에 직접 읽고 쓰므로 백엔드 엔드포인트가 없습니다.

### CORS
기본 허용 오리진은 `http://localhost:5173` 입니다. 필요 시 `.env`의 `ALLOWED_ORIGINS`를 수정하세요.

