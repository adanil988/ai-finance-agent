-- FAZ 8: LangGraph analysis workflow persistence tables.
-- Tables: analysis_jobs, analysis_results, agent_runs
-- Strict rules applied:
--   - ENABLE + FORCE ROW LEVEL SECURITY on all 3 tables.
--   - Role target via `to authenticated` (never deprecated auth.role()).
--   - (select auth.uid()) initPlan wrapper for RLS performance.
--   - Cross-table job_id ownership checks on analysis_results and agent_runs.
--   - Partial unique index on (user_id, idempotency_key) to prevent duplicate jobs.
--   - Numeric cost stored cleanly as numeric(12, 6); zero binary float.

-- 1. analysis_jobs
create table if not exists public.analysis_jobs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  status text not null default 'queued' check (
    status in ('queued', 'running', 'needs_input', 'completed', 'failed', 'cancelled')
  ),
  input_type text not null default 'free_text' check (
    input_type in ('free_text', 'csv', 'manual')
  ),
  currency char(3) not null default 'TRY' check (currency ~ '^[A-Z]{3}$'),
  period_start date,
  period_end date,
  idempotency_key text check (
    idempotency_key is null or char_length(trim(idempotency_key)) between 1 and 128
  ),
  workflow_run_id text,
  error_code text,
  created_at timestamptz not null default now(),
  started_at timestamptz,
  completed_at timestamptz,
  updated_at timestamptz not null default now(),
  constraint analysis_jobs_period_order_chk check (
    period_start is null or period_end is null or period_end >= period_start
  )
);

create unique index if not exists analysis_jobs_user_idempotency_uidx
  on public.analysis_jobs (user_id, idempotency_key)
  where idempotency_key is not null;

create index if not exists analysis_jobs_user_created_idx
  on public.analysis_jobs (user_id, created_at desc);

revoke all on public.analysis_jobs from public, anon;
grant select, insert, update, delete on public.analysis_jobs to authenticated;

alter table public.analysis_jobs enable row level security;
alter table public.analysis_jobs force row level security;

create policy "analysis_jobs_select_own"
  on public.analysis_jobs
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy "analysis_jobs_insert_own"
  on public.analysis_jobs
  for insert
  to authenticated
  with check ((select auth.uid()) = user_id);

create policy "analysis_jobs_update_own"
  on public.analysis_jobs
  for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

create policy "analysis_jobs_delete_own"
  on public.analysis_jobs
  for delete
  to authenticated
  using ((select auth.uid()) = user_id);

drop trigger if exists trg_analysis_jobs_set_updated_at on public.analysis_jobs;
create trigger trg_analysis_jobs_set_updated_at
  before update on public.analysis_jobs
  for each row
  execute function private.set_updated_at();

-- 2. analysis_results
create table if not exists public.analysis_results (
  id uuid primary key default gen_random_uuid(),
  job_id uuid not null unique references public.analysis_jobs (id) on delete cascade,
  user_id uuid not null references auth.users (id) on delete cascade,
  summary_json jsonb not null default '{}'::jsonb,
  metrics_json jsonb,
  insights_json jsonb not null default '[]'::jsonb,
  risks_json jsonb not null default '[]'::jsonb,
  recommendations_json jsonb not null default '[]'::jsonb,
  critic_status text check (
    critic_status is null
    or critic_status in ('approved', 'needs_revision', 'needs_user_clarification', 'needs_review')
  ),
  needs_user_review boolean not null default false,
  disclaimer text not null default 'Bu çıktı finansal farkındalık ve eğitim amaçlıdır; profesyonel finansal danışmanlık değildir.',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists analysis_results_user_created_idx
  on public.analysis_results (user_id, created_at desc);

revoke all on public.analysis_results from public, anon;
grant select, insert, update, delete on public.analysis_results to authenticated;

alter table public.analysis_results enable row level security;
alter table public.analysis_results force row level security;

create policy "analysis_results_select_own"
  on public.analysis_results
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy "analysis_results_insert_own"
  on public.analysis_results
  for insert
  to authenticated
  with check (
    (select auth.uid()) = user_id
    and exists (
      select 1
      from public.analysis_jobs j
      where j.id = job_id
        and j.user_id = (select auth.uid())
    )
  );

create policy "analysis_results_update_own"
  on public.analysis_results
  for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check (
    (select auth.uid()) = user_id
    and exists (
      select 1
      from public.analysis_jobs j
      where j.id = job_id
        and j.user_id = (select auth.uid())
    )
  );

create policy "analysis_results_delete_own"
  on public.analysis_results
  for delete
  to authenticated
  using ((select auth.uid()) = user_id);

drop trigger if exists trg_analysis_results_set_updated_at on public.analysis_results;
create trigger trg_analysis_results_set_updated_at
  before update on public.analysis_results
  for each row
  execute function private.set_updated_at();

-- 3. agent_runs
create table if not exists public.agent_runs (
  id uuid primary key default gen_random_uuid(),
  job_id uuid not null references public.analysis_jobs (id) on delete cascade,
  user_id uuid not null references auth.users (id) on delete cascade,
  agent_name text not null check (char_length(trim(agent_name)) between 1 and 80),
  model_provider text not null default 'deterministic',
  model_id text not null default 'deterministic',
  status text not null check (status in ('ok', 'short_circuited', 'paused', 'failed')),
  input_hash text check (input_hash is null or char_length(input_hash) = 64),
  output_json jsonb not null default '{}'::jsonb,
  latency_ms integer not null default 0 check (latency_ms >= 0),
  token_usage jsonb not null default '{}'::jsonb,
  estimated_cost numeric(12, 6) check (estimated_cost is null or estimated_cost >= 0),
  created_at timestamptz not null default now()
);

create index if not exists agent_runs_job_created_idx
  on public.agent_runs (job_id, created_at asc);

create index if not exists agent_runs_user_created_idx
  on public.agent_runs (user_id, created_at desc);

revoke all on public.agent_runs from public, anon;
grant select, insert, update, delete on public.agent_runs to authenticated;

alter table public.agent_runs enable row level security;
alter table public.agent_runs force row level security;

create policy "agent_runs_select_own"
  on public.agent_runs
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy "agent_runs_insert_own"
  on public.agent_runs
  for insert
  to authenticated
  with check (
    (select auth.uid()) = user_id
    and exists (
      select 1
      from public.analysis_jobs j
      where j.id = job_id
        and j.user_id = (select auth.uid())
    )
  );

create policy "agent_runs_update_own"
  on public.agent_runs
  for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check (
    (select auth.uid()) = user_id
    and exists (
      select 1
      from public.analysis_jobs j
      where j.id = job_id
        and j.user_id = (select auth.uid())
    )
  );

create policy "agent_runs_delete_own"
  on public.agent_runs
  for delete
  to authenticated
  using ((select auth.uid()) = user_id);
