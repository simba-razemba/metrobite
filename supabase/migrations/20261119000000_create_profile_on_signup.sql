-- Create each student's profile row automatically when their account is made.
--
-- The sign-up page used to insert into public.profiles itself, right after
-- supabase.auth.signUp(). With email confirmation turned on (as it is on the
-- hosted project), signUp() returns no session until the student clicks the
-- link in their email, so that insert ran unauthenticated and the
-- "own profile insert" RLS policy correctly rejected it -- leaving an account
-- with no profile, which favorites, meal plans and price submissions need.
--
-- The page now passes name/school/budget as user metadata on signUp(), and
-- this SECURITY DEFINER trigger copies them into public.profiles as part of
-- creating the auth user, so it works whether or not email confirmation is on.

create function public.handle_new_user() returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  insert into public.profiles (id, name, school, weekly_budget_cents)
  values (
    new.id,
    coalesce(
      nullif(trim(new.raw_user_meta_data ->> 'name'), ''),
      split_part(new.email, '@', 1)
    ),
    nullif(trim(new.raw_user_meta_data ->> 'school'), ''),
    case
      when (new.raw_user_meta_data ->> 'weekly_budget_cents') ~ '^[0-9]{1,9}$'
        then (new.raw_user_meta_data ->> 'weekly_budget_cents')::integer
    end
  )
  on conflict (id) do nothing;
  return new;
end;
$$;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- Backfill: accounts created before this fix that ended up without a profile.
insert into public.profiles (id, name, school, weekly_budget_cents)
select
  u.id,
  coalesce(nullif(trim(u.raw_user_meta_data ->> 'name'), ''), split_part(u.email, '@', 1)),
  nullif(trim(u.raw_user_meta_data ->> 'school'), ''),
  case
    when (u.raw_user_meta_data ->> 'weekly_budget_cents') ~ '^[0-9]{1,9}$'
      then (u.raw_user_meta_data ->> 'weekly_budget_cents')::integer
  end
from auth.users u
left join public.profiles p on p.id = u.id
where p.id is null;
