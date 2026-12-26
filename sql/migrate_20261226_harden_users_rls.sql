-- 2026-12-26: users RLS 강화 + 함수 권한 정리
-- (Supabase 마이그레이션 harden_users_rls_and_function_grants 으로 적용됨)

-- users: 본인 또는 관리자만 조회 (학번 = 초기 비밀번호 노출 방지)
drop policy users_select_authenticated on public.users;
create policy users_select_self_or_admin on public.users for select to authenticated
  using (id = (select auth.uid()) or (select public.is_admin()));

-- 본인 직접 수정 금지 (must_change_password 우회 방지). 비밀번호 변경은 백엔드가 처리한다.
drop policy users_update_own on public.users;

-- auth.uid()/is_admin()을 행마다 재평가하지 않도록 initplan으로
alter policy reservations_insert_own on public.reservations
  with check (reserved_by = (select auth.uid()) or (select public.is_admin()));
alter policy reservations_update_owner_admin on public.reservations
  using (reserved_by = (select auth.uid()) or (select public.is_admin()));
alter policy reservations_delete_owner_admin on public.reservations
  using (reserved_by = (select auth.uid()) or (select public.is_admin()));

alter function public.is_admin() set search_path = public;
alter function public.set_updated_at() set search_path = public;

-- 트리거 함수는 API로 호출될 필요가 없다. is_admin()은 정책 평가용으로 authenticated만 유지.
revoke execute on function public.sync_auth_user_to_public_users() from public, anon, authenticated;
revoke execute on function public.set_updated_at() from public, anon, authenticated;
revoke execute on function public.is_admin() from public, anon;

-- users_student_id_key(unique 제약)와 동일한 중복 인덱스
drop index public.idx_users_student_id;
