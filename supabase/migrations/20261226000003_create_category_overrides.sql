-- FAZ 7: Persistent user category overrides for Categorization Agent.
-- Strict rules applied:
--   - ENABLE + FORCE ROW LEVEL SECURITY.
--   - Role target via `to authenticated` (never deprecated auth.role()).
--   - (select auth.uid()) initPlan wrapper for RLS performance.
--   - Both USING and WITH CHECK on UPDATE, plus cross-user category ownership checks.
--   - Indexes on FK and unique user pattern lookup columns.

create table if not exists public.category_overrides (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  normalized_pattern text not null check (char_length(trim(normalized_pattern)) between 1 and 240),
  category_id uuid not null references public.categories (id) on delete cascade,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create unique index if not exists category_overrides_user_pattern_uidx
  on public.category_overrides (user_id, normalized_pattern);

create index if not exists category_overrides_category_id_idx
  on public.category_overrides (category_id);

revoke all on public.category_overrides from public, anon;
grant select, insert, update, delete on public.category_overrides to authenticated;

alter table public.category_overrides enable row level security;
alter table public.category_overrides force row level security;

create policy "category_overrides_select_own"
  on public.category_overrides
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy "category_overrides_insert_own"
  on public.category_overrides
  for insert
  to authenticated
  with check (
    (select auth.uid()) = user_id
    and exists (
      select 1
      from public.categories c
      where c.id = category_id
        and (c.is_system = true or c.user_id = (select auth.uid()))
    )
  );

create policy "category_overrides_update_own"
  on public.category_overrides
  for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check (
    (select auth.uid()) = user_id
    and exists (
      select 1
      from public.categories c
      where c.id = category_id
        and (c.is_system = true or c.user_id = (select auth.uid()))
    )
  );

create policy "category_overrides_delete_own"
  on public.category_overrides
  for delete
  to authenticated
  using ((select auth.uid()) = user_id);

drop trigger if exists trg_category_overrides_set_updated_at on public.category_overrides;
create trigger trg_category_overrides_set_updated_at
  before update on public.category_overrides
  for each row
  execute function private.set_updated_at();
