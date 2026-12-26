-- Reproducible RLS isolation verification for public.profiles
-- Runs inside a transaction and ALWAYS rolls back so zero test rows persist.

begin;

do $$
declare
  v_user_a uuid := '00000000-0000-4000-8000-0000000000a1';
  v_user_b uuid := '00000000-0000-4000-8000-0000000000b2';
  v_count integer;
  v_rows integer;
  v_blocked boolean;
begin
  -- 1. Seed two synthetic auth.users (triggers private.handle_new_user)
  insert into auth.users (
    id, instance_id, aud, role, email, encrypted_password,
    email_confirmed_at, raw_app_meta_data, raw_user_meta_data,
    created_at, updated_at
  ) values
  (
    v_user_a, '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated',
    'rls-test-a@example.invalid', 'not-a-real-hash', now(),
    '{"provider":"email","providers":["email"]}'::jsonb,
    '{"full_name":"Test User A"}'::jsonb, now(), now()
  ),
  (
    v_user_b, '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated',
    'rls-test-b@example.invalid', 'not-a-real-hash', now(),
    '{"provider":"email","providers":["email"]}'::jsonb,
    '{"full_name":"Test User B"}'::jsonb, now(), now()
  );

  select count(*) into v_count
  from public.profiles
  where id in (v_user_a, v_user_b);
  if v_count <> 2 then
    raise exception 'Expected 2 auto-created profiles, got %', v_count;
  end if;

  -- 2. Verify anon cannot read public.profiles
  perform set_config('request.jwt.claims', '', true);
  set local role anon;
  v_blocked := false;
  begin
    perform 1 from public.profiles limit 1;
  exception when insufficient_privilege then
    v_blocked := true;
  end;
  if not v_blocked then
    raise exception 'RLS TEST FAILED: anon role must not access public.profiles';
  end if;

  -- 3. Switch to authenticated User A
  reset role;
  perform set_config(
    'request.jwt.claims',
    json_build_object('sub', v_user_a::text, 'role', 'authenticated', 'aud', 'authenticated')::text,
    true
  );
  set local role authenticated;

  -- User A sees ONLY User A (1 row total among the two)
  select count(*) into v_count from public.profiles where id in (v_user_a, v_user_b);
  if v_count <> 1 then
    raise exception 'RLS TEST FAILED: User A expected 1 visible row, got %', v_count;
  end if;

  -- User A cannot see User B directly
  select count(*) into v_count from public.profiles where id = v_user_b;
  if v_count <> 0 then
    raise exception 'RLS TEST FAILED: User A read User B profile';
  end if;

  -- User A cannot update User B
  update public.profiles set full_name = 'hacked' where id = v_user_b;
  get diagnostics v_rows = row_count;
  if v_rows <> 0 then
    raise exception 'RLS TEST FAILED: User A updated User B profile (% rows)', v_rows;
  end if;

  -- User A CAN update own row
  update public.profiles set full_name = 'Updated User A' where id = v_user_a;
  get diagnostics v_rows = row_count;
  if v_rows <> 1 then
    raise exception 'RLS TEST FAILED: User A could not update own profile';
  end if;

  -- User A cannot insert a profile belonging to User B
  v_blocked := false;
  begin
    insert into public.profiles (id, full_name) values (v_user_b, 'spoofed');
  exception when insufficient_privilege then
    v_blocked := true;
  end;
  if not v_blocked then
    raise exception 'RLS TEST FAILED: User A inserted profile for User B';
  end if;

  -- User A cannot reassign own profile id to User B (WITH CHECK)
  v_blocked := false;
  begin
    update public.profiles set id = v_user_b where id = v_user_a;
  exception when insufficient_privilege then
    v_blocked := true;
  end;
  if not v_blocked then
    raise exception 'RLS TEST FAILED: User A reassigned own profile id to User B';
  end if;

  reset role;
  raise notice 'ALL PROFILES RLS ISOLATION TESTS PASSED';
end;
$$;

rollback;
