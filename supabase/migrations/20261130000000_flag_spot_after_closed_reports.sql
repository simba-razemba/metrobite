-- Hide a spot from search once two different students report it closed.
--
-- The proposal's success criterion: "flagged spots stop showing up in search
-- results". Until now a report only waited for a moderator, so a closed spot
-- kept appearing. Now, when a second distinct student files an open
-- 'closed' report for the same spot, the spot's status flips from 'active'
-- to 'flagged' -- search only shows 'active' spots -- and it waits on the
-- moderation page for a person to confirm it ('closed') or restore it
-- ('active'). Two reporters rather than one, so a single mistaken or
-- malicious report can't remove a spot. Other issue types (wrong price,
-- hours, address) never hide a spot.
--
-- SECURITY DEFINER because students may insert reports but have no update
-- rights on food_spots.

create function public.flag_spot_after_closed_reports() returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
  closed_reporters integer;
begin
  if new.issue <> 'closed' or new.status <> 'open' then
    return new;
  end if;

  select count(distinct reporter_id)
  into closed_reporters
  from public.community_reports
  where spot_id = new.spot_id
    and issue = 'closed'
    and status = 'open';

  if closed_reporters >= 2 then
    update public.food_spots
    set status = 'flagged', updated_at = now()
    where id = new.spot_id
      and status = 'active';
  end if;

  return new;
end;
$$;

create trigger community_reports_flag_closed_spot
  after insert on public.community_reports
  for each row execute function public.flag_spot_after_closed_reports();
