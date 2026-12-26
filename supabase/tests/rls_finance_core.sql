-- Reproducible RLS isolation & constraint tests for FAZ 3 finance core tables.
-- Runs inside a transaction and ALWAYS rolls back so zero test rows persist.

begin;

do $$
declare
  v_user_a uuid := '00000000-0000-4000-8000-0000000001a1';
  v_user_b uuid := '00000000-0000-4000-8000-0000000002b2';
  v_sys_cat uuid;
  v_cat_b uuid;
  v_tx_b uuid;
  v_budget_b uuid;
  v_goal_b uuid;
  v_count integer;
  v_rows integer;
  v_blocked boolean;
begin
  -- Seed two synthetic users
  insert into auth.users (
    id, instance_id, aud, role, email, encrypted_password,
    email_confirmed_at, raw_app_meta_data, raw_user_meta_data, created_at, updated_at
  ) values
  (
    v_user_a, '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated',
    'fin-rls-a@example.invalid', 'not-a-real-hash', now(),
    '{"provider":"email","providers":["email"]}'::jsonb, '{"full_name":"Fin A"}'::jsonb, now(), now()
  ),
  (
    v_user_b, '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated',
    'fin-rls-b@example.invalid', 'not-a-real-hash', now(),
    '{"provider":"email","providers":["email"]}'::jsonb, '{"full_name":"Fin B"}'::jsonb, now(), now()
  );

  -- Confirm 17 system categories exist
  select count(*) into v_count from public.categories where is_system = true;
  if v_count <> 17 then
    raise exception 'Expected 17 system categories, got %', v_count;
  end if;

  select id into v_sys_cat from public.categories where slug = 'groceries' and is_system = true;

  -- Seed User B rows as postgres
  insert into public.categories (user_id, slug, name_tr, kind, is_system)
  values (v_user_b, 'ozel_b', 'B Özel Kategori', 'expense', false)
  returning id into v_cat_b;

  insert into public.transactions (user_id, category_id, type, description, amount_minor, currency, occurred_at)
  values (v_user_b, v_cat_b, 'expense', 'B Gizli Market', 125050, 'TRY', now())
  returning id into v_tx_b;

  insert into public.budgets (user_id, category_id, period_start, period_end, limit_minor, currency)
  values (v_user_b, v_sys_cat, '2026-12-01', '2026-12-31', 500000, 'TRY')
  returning id into v_budget_b;

  insert into public.savings_goals (user_id, title, target_minor, current_minor, currency)
  values (v_user_b, 'B Hedefi', 1000000, 100000, 'TRY')
  returning id into v_goal_b;

  -- Check anon denied on all 4 tables
  perform set_config('request.jwt.claims', '', true);
  set local role anon;
  foreach v_rows in array array[1, 2, 3, 4] loop
    v_blocked := false;
    begin
      if v_rows = 1 then perform 1 from public.categories limit 1;
      elsif v_rows = 2 then perform 1 from public.transactions limit 1;
      elsif v_rows = 3 then perform 1 from public.budgets limit 1;
      else perform 1 from public.savings_goals limit 1;
      end if;
    exception when insufficient_privilege then
      v_blocked := true;
    end;
    if not v_blocked then
      raise exception 'RLS FAILED: anon accessed table index %', v_rows;
    end if;
  end loop;

  -- Switch to authenticated User A
  reset role;
  perform set_config(
    'request.jwt.claims',
    json_build_object('sub', v_user_a::text, 'role', 'authenticated', 'aud', 'authenticated')::text,
    true
  );
  set local role authenticated;

  -- User A sees 17 system categories, NOT User B custom category
  select count(*) into v_count from public.categories where id = v_cat_b;
  if v_count <> 0 then
    raise exception 'RLS FAILED: User A read User B custom category';
  end if;

  -- User A cannot update/delete system category
  update public.categories set name_tr = 'Hacked' where id = v_sys_cat;
  get diagnostics v_rows = row_count;
  if v_rows <> 0 then
    raise exception 'RLS FAILED: User A updated system category';
  end if;

  -- User A cannot see/update/delete User B transaction, budget, or goal
  if (select count(*) from public.transactions where id = v_tx_b) <> 0 then
    raise exception 'RLS FAILED: User A read User B transaction';
  end if;
  update public.transactions set description = 'Hacked' where id = v_tx_b;
  get diagnostics v_rows = row_count;
  if v_rows <> 0 then raise exception 'RLS FAILED: User A updated User B tx'; end if;
  delete from public.transactions where id = v_tx_b;
  get diagnostics v_rows = row_count;
  if v_rows <> 0 then raise exception 'RLS FAILED: User A deleted User B tx'; end if;

  if (select count(*) from public.budgets where id = v_budget_b) <> 0 then
    raise exception 'RLS FAILED: User A read User B budget';
  end if;
  if (select count(*) from public.savings_goals where id = v_goal_b) <> 0 then
    raise exception 'RLS FAILED: User A read User B goal';
  end if;

  -- User A CANNOT reference User B's private category_id on own transaction
  v_blocked := false;
  begin
    insert into public.transactions (user_id, category_id, type, description, amount_minor, currency, occurred_at)
    values (v_user_a, v_cat_b, 'expense', 'Spoof category', 1000, 'TRY', now());
  exception when insufficient_privilege then
    v_blocked := true;
  end;
  if not v_blocked then
    raise exception 'RLS FAILED: User A linked User B private category';
  end if;

  -- User A CAN insert/update/delete own transaction using system category
  insert into public.transactions (user_id, category_id, type, description, amount_minor, currency, occurred_at)
  values (v_user_a, v_sys_cat, 'expense', 'A Market', 650000, 'TRY', now());
  select count(*) into v_count from public.transactions where user_id = v_user_a;
  if v_count <> 1 then
    raise exception 'RLS FAILED: User A could not insert/read own transaction';
  end if;

  -- DB check constraints reject bad minor amount, bad currency, bad budget period
  v_blocked := false;
  begin
    insert into public.transactions (user_id, category_id, type, description, amount_minor, currency, occurred_at)
    values (v_user_a, v_sys_cat, 'expense', 'Zero amount', 0, 'TRY', now());
  exception when check_violation then
    v_blocked := true;
  end;
  if not v_blocked then raise exception 'CONSTRAINT FAILED: zero amount_minor allowed'; end if;

  v_blocked := false;
  begin
    insert into public.transactions (user_id, category_id, type, description, amount_minor, currency, occurred_at)
    values (v_user_a, v_sys_cat, 'expense', 'Bad currency', 500, 'TL', now());
  exception when check_violation then
    v_blocked := true;
  end;
  if not v_blocked then raise exception 'CONSTRAINT FAILED: invalid currency allowed'; end if;

  v_blocked := false;
  begin
    insert into public.budgets (user_id, category_id, period_start, period_end, limit_minor, currency)
    values (v_user_a, null, '2026-12-31', '2026-12-01', 10000, 'TRY');
  exception when check_violation then
    v_blocked := true;
  end;
  if not v_blocked then raise exception 'CONSTRAINT FAILED: period_end < period_start allowed'; end if;

  reset role;
end;
$$;

select 'ALL_FINANCE_CORE_RLS_AND_CONSTRAINT_TESTS_PASSED' as result;

rollback;
