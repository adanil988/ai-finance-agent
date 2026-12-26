-- Reproducible RLS isolation tests for FAZ 7 public.category_overrides.
-- Runs inside a transaction and ALWAYS rolls back so zero test rows persist.

begin;

do $$
declare
  v_user_a uuid := '00000000-0000-4000-8000-0000000003a1';
  v_user_b uuid := '00000000-0000-4000-8000-0000000004b2';
  v_sys_groceries uuid;
  v_sys_dining uuid;
  v_cat_a uuid;
  v_override_a uuid;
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
    'cat-ovr-a@example.invalid', 'not-a-real-hash', now(),
    '{"provider":"email","providers":["email"]}'::jsonb, '{"full_name":"Cat A"}'::jsonb, now(), now()
  ),
  (
    v_user_b, '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated',
    'cat-ovr-b@example.invalid', 'not-a-real-hash', now(),
    '{"provider":"email","providers":["email"]}'::jsonb, '{"full_name":"Cat B"}'::jsonb, now(), now()
  );

  select id into v_sys_groceries
    from public.categories where slug = 'groceries' and is_system = true;
  select id into v_sys_dining
    from public.categories where slug = 'dining_out' and is_system = true;

  -- Check anon denied
  perform set_config('request.jwt.claims', '', true);
  set local role anon;
  v_blocked := false;
  begin
    perform 1 from public.category_overrides limit 1;
  exception when insufficient_privilege then
    v_blocked := true;
  end;
  if not v_blocked then
    raise exception 'RLS FAILED: anon accessed public.category_overrides';
  end if;

  -- Switch to authenticated User A
  reset role;
  perform set_config(
    'request.jwt.claims',
    json_build_object('sub', v_user_a::text, 'role', 'authenticated', 'aud', 'authenticated')::text,
    true
  );
  set local role authenticated;

  -- User A creates a custom category and overrides using both system and custom category
  insert into public.categories (user_id, slug, name_tr, kind, is_system)
  values (v_user_a, 'ozel_kahve', 'Özel Kahve', 'expense', false)
  returning id into v_cat_a;

  insert into public.category_overrides (user_id, normalized_pattern, category_id)
  values (v_user_a, 'mahalle bakkal', v_sys_groceries)
  returning id into v_override_a;

  insert into public.category_overrides (user_id, normalized_pattern, category_id)
  values (v_user_a, 'butik kahve', v_cat_a);

  select count(*) into v_count from public.category_overrides where user_id = v_user_a;
  if v_count <> 2 then
    raise exception 'Expected 2 overrides for User A, got %', v_count;
  end if;

  -- Switch to authenticated User B
  reset role;
  perform set_config(
    'request.jwt.claims',
    json_build_object('sub', v_user_b::text, 'role', 'authenticated', 'aud', 'authenticated')::text,
    true
  );
  set local role authenticated;

  -- User B cannot read, update, or delete User A override
  select count(*) into v_count from public.category_overrides where id = v_override_a;
  if v_count <> 0 then
    raise exception 'RLS FAILED: User B read User A override';
  end if;

  update public.category_overrides set category_id = v_sys_dining where id = v_override_a;
  get diagnostics v_rows = row_count;
  if v_rows <> 0 then
    raise exception 'RLS FAILED: User B updated User A override';
  end if;

  delete from public.category_overrides where id = v_override_a;
  get diagnostics v_rows = row_count;
  if v_rows <> 0 then
    raise exception 'RLS FAILED: User B deleted User A override';
  end if;

  -- User B CANNOT attach User A's private category_id to own override
  v_blocked := false;
  begin
    insert into public.category_overrides (user_id, normalized_pattern, category_id)
    values (v_user_b, 'spoof_pattern', v_cat_a);
  exception when insufficient_privilege then
    v_blocked := true;
  end;
  if not v_blocked then
    raise exception 'RLS FAILED: User B inserted override referencing User A private category';
  end if;

  -- User B CAN create own override with system category
  insert into public.category_overrides (user_id, normalized_pattern, category_id)
  values (v_user_b, 'mahalle bakkal', v_sys_dining);

  raise notice 'ALL_CATEGORY_OVERRIDES_RLS_TESTS_PASSED';
end $$;

rollback;
