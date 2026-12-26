-- Reproducible RLS isolation tests for recommendations, imports, reports, user_consents, audit_events.
begin;
create temp table _rls_result (status text) on commit drop;
do $$
declare
  v_user_a uuid := '00000000-0000-4000-8000-0000000007a1';
  v_user_b uuid := '00000000-0000-4000-8000-0000000008b2';
  v_job_a uuid;
  v_rec_a uuid;
  v_rep_a uuid;
  v_imp_a uuid;
  v_con_a uuid;
  v_aud_a uuid;
  v_idx integer;
  v_blocked boolean;
begin
  insert into auth.users (
    id, instance_id, aud, role, email, encrypted_password,
    email_confirmed_at, raw_app_meta_data, raw_user_meta_data, created_at, updated_at
  ) values
  (v_user_a, '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated',
   'rem-a@example.invalid', 'not-a-real-hash', now(),
   '{"provider":"email","providers":["email"]}'::jsonb, '{"full_name":"Rem A"}'::jsonb, now(), now()),
  (v_user_b, '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated',
   'rem-b@example.invalid', 'not-a-real-hash', now(),
   '{"provider":"email","providers":["email"]}'::jsonb, '{"full_name":"Rem B"}'::jsonb, now(), now());

  perform set_config('request.jwt.claims', '', true);
  set local role anon;
  foreach v_idx in array array[1,2,3,4,5] loop
    v_blocked := false;
    begin
      if v_idx = 1 then perform 1 from public.recommendations limit 1;
      elsif v_idx = 2 then perform 1 from public.imports limit 1;
      elsif v_idx = 3 then perform 1 from public.reports limit 1;
      elsif v_idx = 4 then perform 1 from public.user_consents limit 1;
      else perform 1 from public.audit_events limit 1;
      end if;
    exception when insufficient_privilege then v_blocked := true;
    end;
    if not v_blocked then raise exception 'RLS FAILED: anon accessed table %', v_idx; end if;
  end loop;

  reset role;
  perform set_config('request.jwt.claims',
    json_build_object('sub', v_user_a::text, 'role', 'authenticated', 'aud', 'authenticated')::text, true);
  set local role authenticated;

  insert into public.analysis_jobs (user_id, status, input_type, currency)
  values (v_user_a, 'completed', 'free_text', 'TRY') returning id into v_job_a;

  insert into public.recommendations (job_id, user_id, title_tr, rationale_tr, action_tr)
  values (v_job_a, v_user_a, 'Öneri A', 'Gerekçe', 'Aksiyon') returning id into v_rec_a;

  insert into public.imports (user_id, filename, row_count, imported_count)
  values (v_user_a, 'demo.csv', 10, 8) returning id into v_imp_a;

  insert into public.reports (job_id, user_id, title_tr, storage_path)
  values (v_job_a, v_user_a, 'Rapor A', v_user_a::text || '/rapor-a.pdf') returning id into v_rep_a;

  insert into public.user_consents (user_id, consent_type, version, granted)
  values (v_user_a, 'ai_processing', '1.0', true) returning id into v_con_a;

  insert into public.audit_events (user_id, event_type, resource_type, resource_id)
  values (v_user_a, 'report_created', 'report', v_rep_a::text) returning id into v_aud_a;

  reset role;
  perform set_config('request.jwt.claims',
    json_build_object('sub', v_user_b::text, 'role', 'authenticated', 'aud', 'authenticated')::text, true);
  set local role authenticated;

  if (select count(*) from public.recommendations where id = v_rec_a) <> 0 then raise exception 'RLS FAIL rec'; end if;
  if (select count(*) from public.imports where id = v_imp_a) <> 0 then raise exception 'RLS FAIL imp'; end if;
  if (select count(*) from public.reports where id = v_rep_a) <> 0 then raise exception 'RLS FAIL rep'; end if;
  if (select count(*) from public.user_consents where id = v_con_a) <> 0 then raise exception 'RLS FAIL con'; end if;
  if (select count(*) from public.audit_events where id = v_aud_a) <> 0 then raise exception 'RLS FAIL aud'; end if;

  v_blocked := false;
  begin
    insert into public.recommendations (job_id, user_id, title_tr, rationale_tr, action_tr)
    values (v_job_a, v_user_b, 'Spoof', 'x', 'y');
  exception when insufficient_privilege then v_blocked := true;
  end;
  if not v_blocked then raise exception 'RLS FAIL cross-job recommendation'; end if;

  v_blocked := false;
  begin
    insert into public.reports (job_id, user_id, title_tr, storage_path)
    values (v_job_a, v_user_b, 'Spoof', 'evil.pdf');
  exception when insufficient_privilege then v_blocked := true;
  end;
  if not v_blocked then raise exception 'RLS FAIL cross-job report'; end if;

  reset role;
  insert into _rls_result values ('ALL_REMAINING_TABLES_RLS_TESTS_PASSED');
end $$;
select status from _rls_result;
rollback;
