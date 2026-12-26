from datetime import date, datetime, timedelta
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import is_admin_user, require_auth
from app.db import get_supabase
from app.models import (
    Reservation,
    ReservationCreate,
    ReservationCreateResponse,
    ReservationUpdate,
)


router = APIRouter()
RESERVATION_SELECT_COLUMNS = "id,reserved_by,reserved_by_name,title,starts_at,ends_at,debate_id,allow_simultaneous"


@router.get("", response_model=List[Reservation])
def list_reservations(
    start: Optional[date] = Query(default=None),
    end: Optional[date] = Query(default=None),
    date_eq: Optional[date] = Query(default=None, alias="date"),
):
    """starts_at 기준 [start, end) 범위의 예약. `date`는 하루치 단축 표기."""
    sb = get_supabase()
    query = sb.table("reservations").select(RESERVATION_SELECT_COLUMNS)
    if date_eq is not None:
        start = date_eq
        end = date_eq + timedelta(days=1)

    if start is not None:
        query = query.gte("starts_at", f"{start.isoformat()}T00:00:00Z")
    if end is not None:
        query = query.lt("starts_at", f"{end.isoformat()}T00:00:00Z")

    resp = query.order("starts_at", desc=False).execute()
    return resp.data or []


def _warn_opponent_same_debate(sb, debate_id: UUID, reserved_by: UUID, starts_at: datetime, ends_at: datetime) -> bool:
    """같은 토론의 상대 진영이 겹치는 시간에 이미 예약했는지 확인한다."""
    my_side_resp = (
        sb.table("debate_participants")
        .select("side")
        .eq("debate_id", str(debate_id))
        .eq("user_id", str(reserved_by))
        .limit(1)
        .execute()
    )
    if not my_side_resp.data:
        raise HTTPException(status_code=400, detail="해당 토론 참가자만 선택할 수 있습니다.")
    opponent_side = "con" if my_side_resp.data[0]["side"] == "pro" else "pro"

    others = (
        sb.table("reservations")
        .select("reserved_by")
        .eq("debate_id", str(debate_id))
        .lt("starts_at", ends_at.isoformat())
        .gt("ends_at", starts_at.isoformat())
        .execute()
    )
    user_ids = [row["reserved_by"] for row in others.data or [] if row.get("reserved_by")]
    if not user_ids:
        return False

    opponents = (
        sb.table("debate_participants")
        .select("user_id")
        .eq("debate_id", str(debate_id))
        .eq("side", opponent_side)
        .in_("user_id", user_ids)
        .limit(1)
        .execute()
    )
    return bool(opponents.data)


@router.post("", response_model=ReservationCreateResponse)
def create_reservation(payload: ReservationCreate, user_id: str = Depends(require_auth)):
    if payload.ends_at <= payload.starts_at:
        raise HTTPException(status_code=400, detail="종료 시각은 시작 시각보다 뒤여야 합니다.")

    # 본인 명의 예약인지 확인 (admin은 타인 대리 예약 가능)
    if payload.reserved_by is None:
        payload = payload.model_copy(update={"reserved_by": UUID(user_id)})
    elif str(payload.reserved_by) != user_id and not is_admin_user(user_id):
        raise HTTPException(status_code=403, detail="본인 명의로만 예약할 수 있습니다.")

    sb = get_supabase()

    # 동시 예약 허용 검사 (최대 2팀)
    overlap_resp = (
        sb.table("reservations")
        .select("id, allow_simultaneous")
        .lt("starts_at", payload.ends_at.isoformat())
        .gt("ends_at", payload.starts_at.isoformat())
        .execute()
    )
    existing = overlap_resp.data or []

    if len(existing) >= 2:
        raise HTTPException(status_code=409, detail="이미 해당 시간대에 최대 예약 인원(2팀)이 차 있습니다.")

    if len(existing) == 1:
        if not existing[0].get("allow_simultaneous", False):
            raise HTTPException(status_code=409, detail="해당 시간대의 기존 예약이 동시 예약을 허용하지 않습니다.")
        if not payload.allow_simultaneous:
            raise HTTPException(status_code=409, detail="이미 예약된 시간대에는 동시 예약 허용이 필요합니다.")

    warn_opponent = False
    if payload.debate_id:
        warn_opponent = _warn_opponent_same_debate(
            sb,
            payload.debate_id,
            payload.reserved_by,
            payload.starts_at,
            payload.ends_at,
        )

    resp = sb.table("reservations").insert(payload.model_dump(mode="json", exclude_none=True)).execute()
    if not resp.data:
        raise HTTPException(status_code=500, detail="Failed to create reservation")
    return {"reservation": resp.data[0], "warn_opponent_booked": warn_opponent}


def _get_own_reservation(sb, reservation_id: str, user_id: str, action: str) -> dict:
    """예약을 조회하고 본인(또는 admin) 소유인지 확인한다."""
    found = (
        sb.table("reservations")
        .select(RESERVATION_SELECT_COLUMNS)
        .eq("id", reservation_id)
        .limit(1)
        .execute()
    )
    if not found.data:
        raise HTTPException(status_code=404, detail="Reservation not found")
    row = found.data[0]
    if str(row.get("reserved_by") or "") != user_id and not is_admin_user(user_id):
        raise HTTPException(status_code=403, detail=f"본인의 예약만 {action}할 수 있습니다.")
    return row


@router.delete("/{reservation_id}")
def cancel_reservation(reservation_id: UUID, user_id: str = Depends(require_auth)):
    sb = get_supabase()
    _get_own_reservation(sb, str(reservation_id), user_id, "취소")
    sb.table("reservations").delete().eq("id", str(reservation_id)).execute()
    return {"ok": True, "id": str(reservation_id)}


@router.patch("/{reservation_id}", response_model=Reservation)
def update_reservation(reservation_id: UUID, payload: ReservationUpdate, user_id: str = Depends(require_auth)):
    sb = get_supabase()
    row = _get_own_reservation(sb, str(reservation_id), user_id, "수정")

    update_dict = payload.model_dump(exclude_none=True)
    if not update_dict:
        return row

    # update는 변경된 행을 돌려주므로 재조회 왕복이 필요 없다
    updated = sb.table("reservations").update(update_dict).eq("id", str(reservation_id)).execute()
    if not updated.data:
        raise HTTPException(status_code=404, detail="Reservation not found")
    return updated.data[0]
