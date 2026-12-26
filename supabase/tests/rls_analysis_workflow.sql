-- Reproducible RLS isolation & idempotency tests for FAZ 8 workflow tables.
-- Runs inside a transaction and ALWAYS rolls back so zero test rows persist.

begin;

create temp table _rls_result (status text) on commit drop;

do $$
declare
  v_user_a uuid := '00000000-0000-4000-8000-0000000005a1';
  v_user_b uuid := '00000000-0000-4000-8000-0000000006b2';
  v_job_a uuid;
  v_result_a uuid;
  v_run_a uuid;
  v_rows integer;
  v_idx integer;
  v_blocked boolean;
begin
  insert into auth.users (
    id, instance_id, aud, role, email, encrypted_password,
    email_confirmed_at, raw_app_meta_data, raw_user_meta_data, created_at, updated_at
  ) values
  (
    v_user_a, '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated',
    'wf-rls-a@example.invalid', 'not-a-real-hash', now(),
    '{"provider":"email","providers":["email"]}'::jsonb, '{"full_name":"WF A"}'::jsonb, now(), now()
  ),
  (
    v_user_b, '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated',
    'wf-rls-b@example.invalid', 'not-a-real-hash', now(),
    '{"provider":"email","providers":["email"]}'::jsonb, '{"full_name":"WF B"}'::jsonb, now(), now()
  );

  -- Check anon denied on all 3 tables
  perform set_config('request.jwt.claims', '', true);
  set local role anon;
  foreach v_idx in array array[1, 2, 3] loop
    v_blocked := false;
    begin
      if v_idx = 1 then perform 1 from public.analysis_jobs limit 1;
      elsif v_idx = 2 then perform 1 from public.analysis_results limit 1;
      else perform 1 from public.agent_runs limit 1;
      end if;
    exception when insufficient_privilege then
      v_blocked := true;
    end;
    if not v_blocked then
      raise exception 'RLS FAILED: anon accessed workflow table index %', v_idx;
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

  insert into public.analysis_jobs (user_id, status, input_type, currency, idempotency_key)
  values (v_user_a, 'running', 'free_text', 'TRY', 'idem-key-001')
  returning id into v_job_a;

  -- Duplicate idempotency_key for same user must fail
  v_blocked := false;
  begin
    insert into public.analysis_jobs (user_id, status, input_type, currency, idempotency_key)
    values (v_user_a, 'queued', 'free_text', 'TRY', 'idem-key-001');
  exception when unique_violation then
    v_blocked := true;
  end;
  if not v_blocked then
    raise exception 'CONSTRAINT FAILED: duplicate (user_id, idempotency_key) allowed';
  end if;

  insert into public.analysis_results (job_id, user_id, summary_json, critic_status)
  values (v_job_a, v_user_a, '{"ok":true}'::jsonb, 'approved')
  returning id into v_result_a;

  insert into public.agent_runs (
    job_id, user_id, agent_name, status, input_hash, latency_ms, estimated_cost
  ) values (
    v_job_a, v_user_a, 'extraction_agent', 'ok', repeat('a', 64), 120, 0.000100
  )
  returning id into v_run_a;

  -- Switch to authenticated User B
  reset role;
  perform set_config(
    'request.jwt.claims',
    json_build_object('sub', v_user_b::text, 'role', 'authenticated', 'aud', 'authenticated')::text,
    true
  );
  set local role authenticated;

  -- User B cannot read/update/delete User A's analysis_jobs, analysis_results, agent_runs
  if (select count(*) from public.analysis_jobs where id = v_job_a) <> 0 then
    raise exception 'RLS FAILED: User B read User A analysis_job';
  end if;
  update public.analysis_jobs set status = 'cancelled' where id = v_job_a;
  get diagnostics v_rows = row_count;
  if v_rows <> 0 then raise exception 'RLS FAILED: User B updated User A analysis_job'; end if;
  delete from public.analysis_jobs where id = v_job_a;
  get diagnostics v_rows = row_count;
  if v_rows <> 0 then raise exception 'RLS FAILED: User B deleted User A analysis_job'; end if;

  if (select count(*) from public.analysis_results where id = v_result_a) <> 0 then
    raise exception 'RLS FAILED: User B read User A analysis_result';
  end if;
  if (select count(*) from public.agent_runs where id = v_run_a) <> 0 then
    raise exception 'RLS FAILED: User B read User A agent_run';
  end if;

  -- User B CANNOT attach User A's job_id into own analysis_results or agent_runs
  v_blocked := false;
  begin
    insert into public.analysis_results (job_id, user_id, summary_json)
    values (v_job_a, v_user_b, '{}'::jsonb);
  exception when insufficient_privilege then
    v_blocked := true;
  end;
  if not v_blocked then
    raise exception 'RLS FAILED: User B inserted analysis_result for User A job';
  end if;

  v_blocked := false;
  begin
    insert into public.agent_runs (job_id, user_id, agent_name, status)
    values (v_job_a, v_user_b, 'spoof_agent', 'ok');
  exception when insufficient_privilege then
    v_blocked := true;
  end;
  if not v_blocked then
    raise exception 'RLS FAILED: User B inserted agent_run for User A job';
  end if;

  -- User B CAN use the same idempotency_key independently
  insert into public.analysis_jobs (user_id, status, input_type, currency, idempotency_key)
  values (v_user_b, 'queued', 'free_text', 'TRY', 'idem-key-001');

  reset role;
  insert into _rls_result values ('ALL_ANALYSIS_WORKFLOW_RLS_TESTS_PASSED');
end $$;

select status from _rls_result;
rollback;
