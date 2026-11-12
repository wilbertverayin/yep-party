-- YEP! database: tables, Row Level Security, live updates and photo storage.
-- Safe to run more than once in the Supabase SQL Editor.

create table if not exists public.consents (
  user_id uuid primary key default auth.uid() references auth.users on delete cascade,
  version text not null check (char_length(version) <= 20),
  agreed_at timestamptz not null default now()
);

create table if not exists public.party_hosts (
  user_id uuid primary key references auth.users on delete cascade
);

create table if not exists public.docs (
  path text primary key check (path ~ '^(party/(settings|live|recap)|(words|truths|votes)/[0-9a-f-]{36})$'),
  data jsonb not null check (octet_length(data::text) <= 262144),
  owner uuid not null default auth.uid() references auth.users on delete cascade,
  updated_at timestamptz not null default now()
);

create table if not exists public.presence_state (
  peer text primary key check (peer ~ '^[A-Za-z0-9-]{8,64}$'),
  user_id uuid not null default auth.uid() references auth.users on delete cascade,
  data jsonb not null check (octet_length(data::text) <= 8192),
  updated_at timestamptz not null default now()
);

create or replace function public.is_member() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.consents where user_id = (select auth.uid()));
$$;

create or replace function public.is_host() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.party_hosts where user_id = (select auth.uid()));
$$;

create or replace function public.can_write_doc(p text) returns boolean
language sql stable security definer set search_path = '' as $$
  select case split_part(p, '/', 1)
    when 'party' then public.is_host()
    when 'words' then public.is_member() and split_part(p, '/', 2) = (select auth.uid())::text
    when 'truths' then public.is_member() and split_part(p, '/', 2) = (select auth.uid())::text
    when 'votes' then public.is_member() and split_part(p, '/', 2) = (select auth.uid())::text
    else false
  end;
$$;

revoke all on function public.is_member(), public.is_host(), public.can_write_doc(text) from public, anon;
grant execute on function public.is_member(), public.is_host(), public.can_write_doc(text) to authenticated;

create or replace function public.stamp_owner() returns trigger
language plpgsql set search_path = '' as $$
begin
  if tg_table_name = 'docs' then new.owner := auth.uid(); else new.user_id := auth.uid(); end if;
  new.updated_at := now();
  return new;
end;
$$;

create or replace function public.broadcast_change() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if tg_table_name = 'docs' then
    perform realtime.send(
      jsonb_build_object('path', new.path, 'data', new.data,
        't', (extract(epoch from new.updated_at) * 1000)::bigint),
      'doc', 'yep:party', true);
  else
    perform realtime.send(
      jsonb_build_object('peer', new.peer, 'by', new.user_id, 'p', new.data,
        't', (extract(epoch from new.updated_at) * 1000)::bigint),
      'pres', 'yep:party', true);
  end if;
  return null;
end;
$$;

drop trigger if exists docs_stamp on public.docs;
create trigger docs_stamp before insert or update on public.docs
  for each row execute function public.stamp_owner();
drop trigger if exists docs_broadcast on public.docs;
create trigger docs_broadcast after insert or update on public.docs
  for each row execute function public.broadcast_change();
drop trigger if exists presence_stamp on public.presence_state;
create trigger presence_stamp before insert or update on public.presence_state
  for each row execute function public.stamp_owner();
drop trigger if exists presence_broadcast on public.presence_state;
create trigger presence_broadcast after insert or update on public.presence_state
  for each row execute function public.broadcast_change();

alter table public.consents enable row level security;
alter table public.party_hosts enable row level security;
alter table public.docs enable row level security;
alter table public.presence_state enable row level security;

revoke all on public.consents, public.party_hosts, public.docs, public.presence_state from anon, authenticated;
grant select, insert on public.consents to authenticated;
grant select on public.party_hosts to authenticated;
grant select, insert, update on public.docs to authenticated;
grant select, insert, update, delete on public.presence_state to authenticated;

drop policy if exists "read own consent" on public.consents;
create policy "read own consent" on public.consents for select to authenticated
  using (user_id = (select auth.uid()));
drop policy if exists "give own consent" on public.consents;
create policy "give own consent" on public.consents for insert to authenticated
  with check (user_id = (select auth.uid()));

drop policy if exists "members see hosts" on public.party_hosts;
create policy "members see hosts" on public.party_hosts for select to authenticated
  using ((select public.is_member()));

drop policy if exists "members read docs" on public.docs;
create policy "members read docs" on public.docs for select to authenticated
  using ((select public.is_member()));
drop policy if exists "write allowed docs" on public.docs;
create policy "write allowed docs" on public.docs for insert to authenticated
  with check (public.can_write_doc(path));
drop policy if exists "update allowed docs" on public.docs;
create policy "update allowed docs" on public.docs for update to authenticated
  using (public.can_write_doc(path)) with check (public.can_write_doc(path));

drop policy if exists "members read presence" on public.presence_state;
create policy "members read presence" on public.presence_state for select to authenticated
  using ((select public.is_member()));
drop policy if exists "write own presence" on public.presence_state;
create policy "write own presence" on public.presence_state for insert to authenticated
  with check ((select public.is_member()) and user_id = (select auth.uid()));
drop policy if exists "update own presence" on public.presence_state;
create policy "update own presence" on public.presence_state for update to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
drop policy if exists "delete own presence" on public.presence_state;
create policy "delete own presence" on public.presence_state for delete to authenticated
  using (user_id = (select auth.uid()));

-- Members may listen on the party channel and mark themselves online; nobody may broadcast from the browser.
drop policy if exists "yep members listen" on realtime.messages;
create policy "yep members listen" on realtime.messages for select to authenticated
  using (realtime.topic() = 'yep:party' and extension in ('broadcast', 'presence') and (select public.is_member()));
drop policy if exists "yep members go online" on realtime.messages;
create policy "yep members go online" on realtime.messages for insert to authenticated
  with check (realtime.topic() = 'yep:party' and extension = 'presence' and (select public.is_member()));

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('photos', 'photos', false, 33554432,
  array['image/jpeg', 'image/png', 'image/gif', 'image/webp', 'video/mp4', 'video/webm', 'video/quicktime', 'application/pdf'])
on conflict (id) do update set public = false, file_size_limit = excluded.file_size_limit,
  allowed_mime_types = excluded.allowed_mime_types;

drop policy if exists "yep members view photos" on storage.objects;
create policy "yep members view photos" on storage.objects for select to authenticated
  using (bucket_id = 'photos' and (select public.is_member()));
drop policy if exists "yep upload own photos" on storage.objects;
create policy "yep upload own photos" on storage.objects for insert to authenticated
  with check (bucket_id = 'photos' and (select public.is_member())
    and (storage.foldername(name))[1] = (select auth.uid())::text);
drop policy if exists "yep replace own photos" on storage.objects;
create policy "yep replace own photos" on storage.objects for update to authenticated
  using (bucket_id = 'photos' and (storage.foldername(name))[1] = (select auth.uid())::text)
  with check (bucket_id = 'photos' and (storage.foldername(name))[1] = (select auth.uid())::text);
drop policy if exists "yep delete own photos" on storage.objects;
create policy "yep delete own photos" on storage.objects for delete to authenticated
  using (bucket_id = 'photos' and (storage.foldername(name))[1] = (select auth.uid())::text);
