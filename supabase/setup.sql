-- Run once in Supabase SQL Editor as project owner. No personal data in Git.
begin;
create table if not exists public.job_radar_members (
  user_id uuid primary key references auth.users(id) on delete cascade
);
create table if not exists public.job_radar_workspace (
  id text primary key check (id = 'shared'),
  revision bigint not null default 0 check (revision >= 0),
  decisions jsonb not null default '{}'::jsonb
    check (jsonb_typeof(decisions) = 'object' and octet_length(decisions::text) <= 4000000)
);
alter table public.job_radar_members enable row level security;
alter table public.job_radar_workspace enable row level security;
revoke all on public.job_radar_members, public.job_radar_workspace from public, anon, authenticated;
grant select on public.job_radar_members to authenticated;
grant select on public.job_radar_workspace to authenticated;
grant update (revision, decisions) on public.job_radar_workspace to authenticated;
drop policy if exists radar_member_self on public.job_radar_members;
create policy radar_member_self on public.job_radar_members for select to authenticated
  using (user_id = (select auth.uid()));
drop policy if exists radar_read on public.job_radar_workspace;
create policy radar_read on public.job_radar_workspace for select to authenticated
  using (exists (select 1 from public.job_radar_members where user_id = (select auth.uid())));
drop policy if exists radar_update on public.job_radar_workspace;
create policy radar_update on public.job_radar_workspace for update to authenticated
  using (exists (select 1 from public.job_radar_members where user_id = (select auth.uid())))
  with check (exists (select 1 from public.job_radar_members where user_id = (select auth.uid())));
insert into public.job_radar_workspace(id) values ('shared') on conflict (id) do nothing;
commit;
-- Create the two accounts in Authentication > Users first.
-- Copy their User UIDs and run the following separately after replacing placeholders:
-- insert into public.job_radar_members(user_id) values
--   ('FIRST_USER_UUID'), ('SECOND_USER_UUID') on conflict do nothing;
