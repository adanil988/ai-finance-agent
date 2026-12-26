-- FAZ 3: Finance Core Data Model (categories, transactions, budgets, savings_goals)
-- Strict rules applied:
--   - All monetary values stored as BIGINT minor units (TRY -> kurus). ZERO float.
--   - ENABLE + FORCE ROW LEVEL SECURITY on all 4 tables.
--   - Role target via `to authenticated` (never deprecated auth.role()).
--   - (select auth.uid()) initPlan wrapper for RLS performance.
--   - Both USING and WITH CHECK on UPDATE, plus cross-user category ownership checks.
--   - Indexes on all FK and RLS filter columns.

-- 1. Categories
create table if not exists public.categories (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users (id) on delete cascade,
  slug text not null check (slug ~ '^[a-z0-9_]+$'),
  name_tr text not null check (char_length(trim(name_tr)) between 1 and 100),
  kind text not null default 'expense' check (kind in ('income', 'expense', 'debt_payment', 'saving', 'both')),
  is_essential boolean not null default false,
  is_system boolean not null default false,
  sort_order integer not null default 100,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint categories_ownership_chk check (
    (is_system = true and user_id is null) or
    (is_system = false and user_id is not null)
  )
);

create unique index if not exists categories_system_slug_uidx
  on public.categories (slug)
  where user_id is null;

create unique index if not exists categories_user_slug_uidx
  on public.categories (user_id, slug)
  where user_id is not null;

create index if not exists categories_user_id_idx
  on public.categories (user_id)
  where user_id is not null;

revoke all on public.categories from public, anon;
grant select, insert, update, delete on public.categories to authenticated;

alter table public.categories enable row level security;
alter table public.categories force row level security;

create policy "categories_select_visible"
  on public.categories
  for select
  to authenticated
  using (is_system = true or (select auth.uid()) = user_id);

create policy "categories_insert_own"
  on public.categories
  for insert
  to authenticated
  with check (is_system = false and (select auth.uid()) = user_id);

create policy "categories_update_own"
  on public.categories
  for update
  to authenticated
  using (is_system = false and (select auth.uid()) = user_id)
  with check (is_system = false and (select auth.uid()) = user_id);

create policy "categories_delete_own"
  on public.categories
  for delete
  to authenticated
  using (is_system = false and (select auth.uid()) = user_id);

drop trigger if exists trg_categories_set_updated_at on public.categories;
create trigger trg_categories_set_updated_at
  before update on public.categories
  for each row
  execute function private.set_updated_at();

-- Seed 15 standard Turkish expense/debt/saving categories + 2 income categories (idempotent)
insert into public.categories (user_id, slug, name_tr, kind, is_essential, is_system, sort_order)
values
  (null, 'salary_income',   'Maaş / Düzenli Gelir',    'income',       false, true,  1),
  (null, 'other_income',    'Ek Gelir',                'income',       false, true,  2),
  (null, 'housing',         'Konut / Kira',            'expense',      true,  true, 10),
  (null, 'utilities',       'Faturalar',               'expense',      true,  true, 20),
  (null, 'groceries',       'Market / Gıda',           'expense',      true,  true, 30),
  (null, 'dining_out',      'Restoran / Dışarıda Yemek','expense',     false, true, 40),
  (null, 'transportation',  'Ulaşım',                  'expense',      true,  true, 50),
  (null, 'health',          'Sağlık',                  'expense',      true,  true, 60),
  (null, 'education',       'Eğitim',                  'expense',      true,  true, 70),
  (null, 'family_children', 'Çocuk / Aile',            'expense',      true,  true, 80),
  (null, 'clothing_care',   'Giyim / Kişisel Bakım',   'expense',      false, true, 90),
  (null, 'entertainment',   'Eğlence',                 'expense',      false, true, 100),
  (null, 'subscriptions',   'Abonelikler',             'expense',      false, true, 110),
  (null, 'debt_payment',    'Borç / Kredi Ödemesi',    'debt_payment', true,  true, 120),
  (null, 'savings',         'Tasarruf',                'saving',       false, true, 130),
  (null, 'taxes_official',  'Vergi / Resmi Ödeme',     'expense',      true,  true, 140),
  (null, 'other',           'Diğer',                   'both',         false, true, 999)
on conflict (slug) where user_id is null do nothing;

-- 2. Transactions
create table if not exists public.transactions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  account_id uuid,
  category_id uuid references public.categories (id) on delete set null,
  type text not null check (type in ('income', 'expense', 'debt_payment', 'saving')),
  description text not null check (char_length(trim(description)) between 1 and 500),
  amount_minor bigint not null check (amount_minor > 0),
  currency char(3) not null default 'TRY' check (currency ~ '^[A-Z]{3}$'),
  occurred_at timestamptz not null,
  is_approximate boolean not null default false,
  source text not null default 'manual' check (source in ('manual', 'ai_extraction', 'csv_import')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists transactions_user_occurred_idx
  on public.transactions (user_id, occurred_at desc);

create index if not exists transactions_user_type_idx
  on public.transactions (user_id, type);

create index if not exists transactions_category_id_idx
  on public.transactions (category_id);

revoke all on public.transactions from public, anon;
grant select, insert, update, delete on public.transactions to authenticated;

alter table public.transactions enable row level security;
alter table public.transactions force row level security;

create policy "transactions_select_own"
  on public.transactions
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy "transactions_insert_own"
  on public.transactions
  for insert
  to authenticated
  with check (
    (select auth.uid()) = user_id
    and (
      category_id is null
      or exists (
        select 1
        from public.categories c
        where c.id = category_id
          and (c.is_system = true or c.user_id = (select auth.uid()))
      )
    )
  );

create policy "transactions_update_own"
  on public.transactions
  for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check (
    (select auth.uid()) = user_id
    and (
      category_id is null
      or exists (
        select 1
        from public.categories c
        where c.id = category_id
          and (c.is_system = true or c.user_id = (select auth.uid()))
      )
    )
  );

create policy "transactions_delete_own"
  on public.transactions
  for delete
  to authenticated
  using ((select auth.uid()) = user_id);

drop trigger if exists trg_transactions_set_updated_at on public.transactions;
create trigger trg_transactions_set_updated_at
  before update on public.transactions
  for each row
  execute function private.set_updated_at();

-- 3. Budgets
create table if not exists public.budgets (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  category_id uuid references public.categories (id) on delete set null,
  period_start date not null,
  period_end date not null,
  limit_minor bigint not null check (limit_minor > 0),
  currency char(3) not null default 'TRY' check (currency ~ '^[A-Z]{3}$'),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint budgets_period_order_chk check (period_end >= period_start)
);

create index if not exists budgets_user_period_idx
  on public.budgets (user_id, period_start, period_end);

create index if not exists budgets_category_id_idx
  on public.budgets (category_id);

create unique index if not exists budgets_user_overall_period_uidx
  on public.budgets (user_id, period_start, period_end, currency)
  where category_id is null;

create unique index if not exists budgets_user_category_period_uidx
  on public.budgets (user_id, category_id, period_start, period_end, currency)
  where category_id is not null;

revoke all on public.budgets from public, anon;
grant select, insert, update, delete on public.budgets to authenticated;

alter table public.budgets enable row level security;
alter table public.budgets force row level security;

create policy "budgets_select_own"
  on public.budgets
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy "budgets_insert_own"
  on public.budgets
  for insert
  to authenticated
  with check (
    (select auth.uid()) = user_id
    and (
      category_id is null
      or exists (
        select 1
        from public.categories c
        where c.id = category_id
          and (c.is_system = true or c.user_id = (select auth.uid()))
      )
    )
  );

create policy "budgets_update_own"
  on public.budgets
  for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check (
    (select auth.uid()) = user_id
    and (
      category_id is null
      or exists (
        select 1
        from public.categories c
        where c.id = category_id
          and (c.is_system = true or c.user_id = (select auth.uid()))
      )
    )
  );

create policy "budgets_delete_own"
  on public.budgets
  for delete
  to authenticated
  using ((select auth.uid()) = user_id);

drop trigger if exists trg_budgets_set_updated_at on public.budgets;
create trigger trg_budgets_set_updated_at
  before update on public.budgets
  for each row
  execute function private.set_updated_at();

-- 4. Savings Goals
create table if not exists public.savings_goals (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  title text not null check (char_length(trim(title)) between 1 and 150),
  target_minor bigint not null check (target_minor > 0),
  current_minor bigint not null default 0 check (current_minor >= 0),
  currency char(3) not null default 'TRY' check (currency ~ '^[A-Z]{3}$'),
  target_date date,
  status text not null default 'active' check (status in ('active', 'completed', 'paused', 'cancelled')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists savings_goals_user_status_idx
  on public.savings_goals (user_id, status);

revoke all on public.savings_goals from public, anon;
grant select, insert, update, delete on public.savings_goals to authenticated;

alter table public.savings_goals enable row level security;
alter table public.savings_goals force row level security;

create policy "savings_goals_select_own"
  on public.savings_goals
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy "savings_goals_insert_own"
  on public.savings_goals
  for insert
  to authenticated
  with check ((select auth.uid()) = user_id);

create policy "savings_goals_update_own"
  on public.savings_goals
  for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

create policy "savings_goals_delete_own"
  on public.savings_goals
  for delete
  to authenticated
  using ((select auth.uid()) = user_id);

drop trigger if exists trg_savings_goals_set_updated_at on public.savings_goals;
create trigger trg_savings_goals_set_updated_at
  before update on public.savings_goals
  for each row
  execute function private.set_updated_at();
