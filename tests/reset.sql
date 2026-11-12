do $$
begin
  if exists (select 1 from auth.users where email not like '%@yep.test') then
    raise exception 'Refusing to reset: real (non-test) accounts exist in this project';
  end if;
end $$;
truncate public.docs, public.presence_state, public.consents, public.party_hosts;
insert into public.party_hosts (user_id) select id from auth.users where email = 'jess@yep.test';
select count(*) as test_accounts from auth.users;
