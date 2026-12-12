begin;
create table if not exists public.job_radar_dismissals (
 event_id uuid primary key,
 vacancy_key text not null,
 company text not null,
 job_title text not null,
 location text not null,
 vacancy_url text not null,
 reason text not null,
 comment text not null default '' check (char_length(comment)<=2000),
 occurred_at text not null,
 recorded_at timestamptz not null default now(),
 recorded_by uuid references auth.users(id) on delete set null
);
-- Update installations created with the original inline reason check too.
alter table public.job_radar_dismissals
 drop constraint if exists job_radar_dismissals_reason_check,
 add constraint job_radar_dismissals_reason_check check (reason in ('irrelevant','expired','location','language','salary','already_applied','duplicate','company','other','unspecified'));
alter table public.job_radar_dismissals enable row level security;
revoke all on public.job_radar_dismissals from public, anon, authenticated;
grant select on public.job_radar_dismissals to authenticated;
drop policy if exists radar_dismissals_read on public.job_radar_dismissals;
create policy radar_dismissals_read on public.job_radar_dismissals for select to authenticated
using (exists (select 1 from public.job_radar_members where user_id=(select auth.uid())));
create or replace function public.job_radar_log_dismissals()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
 insert into public.job_radar_dismissals(event_id,vacancy_key,company,job_title,location,vacancy_url,reason,comment,occurred_at,recorded_by)
 select (ev.value->>'id')::uuid,left(rec.key,2000),
 left(coalesce(rec.value->'job'->>'company',''),500),
 left(coalesce(rec.value->'job'->>'title',''),1000),
 left(coalesce(rec.value->'job'->>'location',''),500),
 left(coalesce(rec.value->'job'->>'url',''),3000),
 case when ev.value->>'reason' in ('irrelevant','expired','location','language','salary','already_applied','duplicate','company','other','unspecified') then ev.value->>'reason' else 'unspecified' end,
 left(coalesce(ev.value->>'comment',''),2000),left(coalesce(ev.value->>'at',''),64),auth.uid()
 from jsonb_each(new.decisions) rec
 cross join lateral jsonb_array_elements(case when jsonb_typeof(rec.value->'dismissEvents')='array' then rec.value->'dismissEvents' else '[]'::jsonb end) ev
 where ev.value->>'id' ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
 on conflict(event_id) do nothing;
 return new;
end;
$$;
revoke all on function public.job_radar_log_dismissals() from public, anon, authenticated;
drop trigger if exists radar_dismissals_log on public.job_radar_workspace;
create trigger radar_dismissals_log after update of decisions on public.job_radar_workspace
for each row execute function public.job_radar_log_dismissals();
-- Backfill any events synced before installing this migration (recorded_by is null).
update public.job_radar_workspace set decisions=decisions where id='shared';
commit;
