-- Let students submit the price they actually paid at a spot.
-- See HANDOFF.md "Next steps" (2026-10-27 entry) for the reasoning:
-- price_source already had a 'community' value and DATA_MODEL.md already
-- described food_spots as "enriched by... community edits" -- this wires
-- that up without letting a single submission overwrite the price
-- directly (no audit trail, no moderation layer to catch a bad one).
-- Instead, food_spots.typical_meal_price_cents is recomputed as the
-- median of all submissions for that spot every time one comes in, via
-- a SECURITY DEFINER trigger (so students only ever need insert rights
-- on price_submissions, never update rights on food_spots itself).
-- A hand-checked price is never overwritten by community submissions.

create table public.price_submissions (
  id uuid primary key default gen_random_uuid(),
  spot_id uuid not null references public.food_spots (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  price_cents integer not null check (price_cents >= 0),
  visited_at date not null default current_date,
  created_at timestamptz not null default now()
);

create index price_submissions_spot_idx on public.price_submissions (spot_id);

alter table public.price_submissions enable row level security;

create policy "own price_submissions select" on public.price_submissions
  for select using (auth.uid() = user_id);
create policy "own price_submissions insert" on public.price_submissions
  for insert with check (auth.uid() = user_id);

create function public.recompute_spot_price() returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
  median_cents integer;
begin
  select percentile_cont(0.5) within group (order by price_cents)
  into median_cents
  from public.price_submissions
  where spot_id = new.spot_id;

  update public.food_spots
  set typical_meal_price_cents = median_cents,
      price_source = 'community',
      updated_at = now()
  where id = new.spot_id
    and price_source in ('unknown', 'community');

  return new;
end;
$$;

create trigger price_submissions_recompute
  after insert on public.price_submissions
  for each row execute function public.recompute_spot_price();
