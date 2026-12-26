-- FAZ 9-14: Remaining core tables (recommendations, imports, reports, user_consents, audit_events).
-- Strict rules applied:
--   - ENABLE + FORCE ROW LEVEL SECURITY on all 5 tables.
--   - Role target via `to authenticated` (never deprecated auth.role()).
--   - (select auth.uid()) initPlan wrapper for RLS performance.
--   - Cross-table job_id ownership checks on recommendations and reports.
--   - All monetary values in BIGINT minor units; zero binary float.

-- 1. recommendations
create table if not exists public.recommendations (
  id uuid primary key default gen_random_uuid(),
  job_id uuid not null references public.analysis_jobs (id) on delete cascade,
  user_id uuid not null references auth.users (id) on delete cascade,
  title_tr text not null check (char_length(trim(title_tr)) between 1 and 160),
  rationale_tr text not null check (char_length(trim(rationale_tr)) between 1 and 500),
  action_tr text not null check (char_length(trim(action_tr)) between 1 and 500),
  priority text not null default 'medium' check (priority in ('low', 'medium', 'high')),
  difficulty text not null default 'moderate' check (difficulty in ('easy', 'moderate', 'hard')),
  estimated_monthly_impact_minor bigint check (
    estimated_monthly_impact_minor is null or estimated_monthly_impact_minor >= 0
  ),
  target_goal_title text,
  user_decision text not null default 'pending' check (
    user_decision in ('pending', 'accepted', 'rejected', 'deferred')
  ),
  decided_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists recommendations_job_id_idx
  on public.recommendations (job_id);

create index if not exists recommendations_user_decision_idx
  on public.recommendations (user_id, user_decision);

revoke all on public.recommendations from public, anon;
grant select, insert, update, delete on public.recommendations to authenticated;

alter table public.recommendations enable row level security;
alter table public.recommendations force row level security;

create policy "recommendations_select_own"
  on public.recommendations
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy "recommendations_insert_own"
  on public.recommendations
  for insert
  to authenticated
  with check (
    (select auth.uid()) = user_id
    and exists (
      select 1 from public.analysis_jobs j
      where j.id = job_id and j.user_id = (select auth.uid())
    )
  );

create policy "recommendations_update_own"
  on public.recommendations
  for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check (
    (select auth.uid()) = user_id
    and exists (
      select 1 from public.analysis_jobs j
      where j.id = job_id and j.user_id = (select auth.uid())
    )
  );

create policy "recommendations_delete_own"
  on public.recommendations
  for delete
  to authenticated
  using ((select auth.uid()) = user_id);

drop trigger if exists trg_recommendations_set_updated_at on public.recommendations;
create trigger trg_recommendations_set_updated_at
  before update on public.recommendations
  for each row
  execute function private.set_updated_at();

-- 2. imports
create table if not exists public.imports (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  filename text not null check (char_length(trim(filename)) between 1 and 200),
  row_count integer not null default 0 check (row_count >= 0),
  imported_count integer not null default 0 check (imported_count >= 0),
  duplicate_count integer not null default 0 check (duplicate_count >= 0),
  error_count integer not null default 0 check (error_count >= 0),
  status text not null default 'previewed' check (
    status in ('previewed', 'committed', 'failed', 'cancelled')
  ),
  created_at timestamptz not null default now()
);

create index if not exists imports_user_created_idx
  on public.imports (user_id, created_at desc);

revoke all on public.imports from public, anon;
grant select, insert, update, delete on public.imports to authenticated;

alter table public.imports enable row level security;
alter table public.imports force row level security;

create policy "imports_select_own"
  on public.imports
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy "imports_insert_own"
  on public.imports
  for insert
  to authenticated
  with check ((select auth.uid()) = user_id);

create policy "imports_update_own"
  on public.imports
  for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

create policy "imports_delete_own"
  on public.imports
  for delete
  to authenticated
  using ((select auth.uid()) = user_id);

-- 3. reports
create table if not exists public.reports (
  id uuid primary key default gen_random_uuid(),
  job_id uuid references public.analysis_jobs (id) on delete set null,
  user_id uuid not null references auth.users (id) on delete cascade,
  title_tr text not null check (char_length(trim(title_tr)) between 1 and 160),
  currency char(3) not null default 'TRY' check (currency ~ '^[A-Z]{3}$'),
  period_start date,
  period_end date,
  storage_path text not null check (char_length(trim(storage_path)) between 1 and 400),
  sha256_hash text check (sha256_hash is null or char_length(sha256_hash) = 64),
  created_at timestamptz not null default now()
);

create index if not exists reports_user_created_idx
  on public.reports (user_id, created_at desc);

create index if not exists reports_job_id_idx
  on public.reports (job_id)
  where job_id is not null;

revoke all on public.reports from public, anon;
grant select, insert, update, delete on public.reports to authenticated;

alter table public.reports enable row level security;
alter table public.reports force row level security;

create policy "reports_select_own"
  on public.reports
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy "reports_insert_own"
  on public.reports
  for insert
  to authenticated
  with check (
    (select auth.uid()) = user_id
    and (
      job_id is null
      or exists (
        select 1 from public.analysis_jobs j
        where j.id = job_id and j.user_id = (select auth.uid())
      )
    )
  );

create policy "reports_update_own"
  on public.reports
  for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check (
    (select auth.uid()) = user_id
    and (
      job_id is null
      or exists (
        select 1 from public.analysis_jobs j
        where j.id = job_id and j.user_id = (select auth.uid())
      )
    )
  );

create policy "reports_delete_own"
  on public.reports
  for delete
  to authenticated
  using ((select auth.uid()) = user_id);

-- 4. user_consents
create table if not exists public.user_consents (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  consent_type text not null check (
    consent_type in ('kvkk_notice', 'ai_processing', 'data_retention')
  ),
  version text not null check (char_length(trim(version)) between 1 and 32),
  granted boolean not null default false,
  granted_at timestamptz not null default now(),
  revoked_at timestamptz
);

create index if not exists user_consents_user_type_idx
  on public.user_consents (user_id, consent_type, granted_at desc);

revoke all on public.user_consents from public, anon;
grant select, insert, update, delete on public.user_consents to authenticated;

alter table public.user_consents enable row level security;
alter table public.user_consents force row level security;

create policy "user_consents_select_own"
  on public.user_consents
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy "user_consents_insert_own"
  on public.user_consents
  for insert
  to authenticated
  with check ((select auth.uid()) = user_id);

create policy "user_consents_update_own"
  on public.user_consents
  for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

create policy "user_consents_delete_own"
  on public.user_consents
  for delete
  to authenticated
  using ((select auth.uid()) = user_id);

-- 5. audit_events (never stores raw financial text or secrets)
create table if not exists public.audit_events (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  event_type text not null check (char_length(trim(event_type)) between 1 and 80),
  resource_type text not null check (char_length(trim(resource_type)) between 1 and 60),
  resource_id text,
  metadata_json jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists audit_events_user_created_idx
  on public.audit_events (user_id, created_at desc);

revoke all on public.audit_events from public, anon;
grant select, insert on public.audit_events to authenticated;

alter table public.audit_events enable row level security;
alter table public.audit_events force row level security;

create policy "audit_events_select_own"
  on public.audit_events
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy "audit_events_insert_own"
  on public.audit_events
  for insert
  to authenticated
  with check ((select auth.uid()) = user_id);
