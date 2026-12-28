-- Opslag voor winkels die bezoekers toevoegen (Supabase). Alles wacht op goedkeuring: zet 'goedgekeurd' op true.
create table if not exists public.toegevoegd (
  id uuid primary key default gen_random_uuid(),
  gemaakt timestamptz not null default now(),
  naam text not null check (char_length(naam) between 2 and 60),
  adres text not null default '' check (char_length(adres) <= 80),
  lat double precision not null check (lat between 50.7 and 53.6),
  lon double precision not null check (lon between 3.3 and 7.3),
  week jsonb check (week is null or (jsonb_typeof(week) = 'array' and jsonb_array_length(week) = 7 and pg_column_size(week) < 1500)),
  goedgekeurd boolean not null default false
);
create schema if not exists prive;
create table if not exists prive.inzendingen (dag date not null, afzender text not null, aantal int not null default 1, primary key (dag, afzender));
alter table public.toegevoegd enable row level security;
alter table prive.inzendingen enable row level security;
revoke all on public.toegevoegd from anon, authenticated;
grant select (id, naam, adres, lat, lon, week) on public.toegevoegd to anon;
drop policy if exists lezen on public.toegevoegd;
create policy lezen on public.toegevoegd for select to anon using (goedgekeurd);
-- Insturen kan alleen via deze functie: hooguit 5 per afzender en 200 in totaal per dag.
-- Van het IP-adres blijft alleen een hash over, die na een dag wordt gewist.
create or replace function public.voeg_toe(p_naam text, p_adres text, p_lat double precision, p_lon double precision, p_week jsonb default null)
returns void language plpgsql security definer set search_path = '' as $$
declare wie text; n int;
begin
  wie := md5(current_date::text || coalesce(split_part(current_setting('request.headers', true)::json->>'x-forwarded-for', ',', 1), '?'));
  delete from prive.inzendingen where dag < current_date;
  if (select coalesce(sum(aantal), 0) from prive.inzendingen where dag = current_date) >= 200 then raise exception 'te druk'; end if;
  insert into prive.inzendingen (dag, afzender) values (current_date, wie)
    on conflict (dag, afzender) do update set aantal = prive.inzendingen.aantal + 1 returning aantal into n;
  if n > 5 then raise exception 'te veel'; end if;
  if p_naam ~* '(https?:|www\.)' or p_adres ~* '(https?:|www\.)' then raise exception 'geen links'; end if;
  insert into public.toegevoegd (naam, adres, lat, lon, week) values (trim(p_naam), trim(coalesce(p_adres, '')), p_lat, p_lon, p_week);
end $$;
revoke all on function public.voeg_toe(text, text, double precision, double precision, jsonb) from public;
grant execute on function public.voeg_toe(text, text, double precision, double precision, jsonb) to anon;
