-- Sentetik geliştirme/demo verisi (gerçek kişisel finans verisi içermez).
-- Kullanım: Yerel geliştirme ortamında bir test kullanıcısı oluşturduktan sonra
-- `v_user_id` değerini değiştirerek manuel olarak çalıştırabilirsiniz.

-- 1. Standart sistem kategorileri migration dosyasıyla otomatik eklenir (17 adet).
--    Tekrar kontrol etmek için:
--    select slug, name_tr, kind, is_essential from public.categories where is_system = true order by sort_order;

-- 2. Örnek sentetik işlemler (PROJECT_PLAN.md Bölüm 1.2 senaryosu — kuruş bazlı BIGINT):
--    Maaş: 52.000,00 TL -> 5200000
--    Kira: 15.000,00 TL -> 1500000
--    Market: 6.500,00 TL -> 650000
--    Ulaşım: 2.000,00 TL -> 200000
--    Dışarıda Yemek: 3.000,00 TL -> 300000
--    Kredi Taksidi: 5.000,00 TL -> 500000
--    Abonelikler: 450,00 TL -> 45000
--    Tasarruf Hedefi: 20.000,00 TL -> 2000000

do $$
declare
  v_user_id uuid := '00000000-0000-0000-0000-000000000000';
begin
  if not exists (select 1 from auth.users where id = v_user_id) then
    raise notice 'Seed skipped: replace v_user_id with an existing auth.users UUID.';
    return;
  end if;

  insert into public.transactions (
    user_id, category_id, type, description, amount_minor, currency, occurred_at, is_approximate, source
  )
  values
    (v_user_id, (select id from public.categories where slug = 'salary_income' and user_id is null), 'income',       'Aylık net maaş (sentetik)',   5200000, 'TRY', '2026-12-01T09:00:00Z', false, 'manual'),
    (v_user_id, (select id from public.categories where slug = 'housing'       and user_id is null), 'expense',      'Aylık kira ödemesi',          1500000, 'TRY', '2026-12-02T10:00:00Z', false, 'manual'),
    (v_user_id, (select id from public.categories where slug = 'groceries'     and user_id is null), 'expense',      'Aylık market alışverişi',      650000, 'TRY', '2026-12-05T14:30:00Z', false, 'manual'),
    (v_user_id, (select id from public.categories where slug = 'transportation'and user_id is null), 'expense',      'Ulaşım giderleri',             200000, 'TRY', '2026-12-08T08:15:00Z', false, 'manual'),
    (v_user_id, (select id from public.categories where slug = 'dining_out'    and user_id is null), 'expense',      'Dışarıda yemek',               300000, 'TRY', '2026-12-10T19:45:00Z', false, 'manual'),
    (v_user_id, (select id from public.categories where slug = 'debt_payment'  and user_id is null), 'debt_payment', 'Kredi taksiti',                500000, 'TRY', '2026-12-15T12:00:00Z', false, 'manual'),
    (v_user_id, (select id from public.categories where slug = 'subscriptions' and user_id is null), 'expense',      'İki dijital abonelik toplamı',  45000, 'TRY', '2026-12-18T11:00:00Z', false, 'manual');

  insert into public.budgets (user_id, category_id, period_start, period_end, limit_minor, currency)
  values
    (v_user_id, null, '2026-12-01', '2026-12-31', 3500000, 'TRY'),
    (v_user_id, (select id from public.categories where slug = 'groceries' and user_id is null), '2026-12-01', '2026-12-31', 750000, 'TRY')
  on conflict do nothing;

  insert into public.savings_goals (user_id, title, target_minor, current_minor, currency, target_date, status)
  values
    (v_user_id, '3 Aylık Acil Durum Birikimi', 2000000, 500000, 'TRY', '2027-03-31', 'active');
end;
$$;
