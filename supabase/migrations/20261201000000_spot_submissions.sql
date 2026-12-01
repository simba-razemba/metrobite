-- Students suggest new food spots; a moderator approves them.
--
-- The proposal's community feature includes "add new spots". A submission
-- never goes straight into food_spots: it waits here as 'pending' until a
-- moderator approves it on /moderate (through the API, which creates the
-- food_spots row, links it to nearby stations and records the submitted
-- price as a normal price_submission). That keeps the proposal's promise
-- that every spot MetroBite shows is a real place someone has checked.

create type submission_status as enum ('pending', 'approved', 'rejected');

create table public.spot_submissions (
  id uuid primary key default gen_random_uuid(),
  submitter_id uuid not null references public.profiles (id) on delete cascade,
  name text not null check (char_length(btrim(name)) between 2 and 120),
  cuisine text check (cuisine is null or char_length(cuisine) <= 60),
  address text not null check (char_length(btrim(address)) between 3 and 200),
  -- Roughly the five boroughs; MetroBite is Manhattan-focused but a spot
  -- near a border station is still useful.
  latitude double precision not null check (latitude between 40.45 and 40.95),
  longitude double precision not null check (longitude between -74.30 and -73.65),
  typical_meal_price_cents integer check (typical_meal_price_cents between 0 and 20000),
  notes text check (notes is null or char_length(notes) <= 500),
  status submission_status not null default 'pending',
  created_spot_id uuid references public.food_spots (id) on delete set null,
  created_at timestamptz not null default now()
);

create index spot_submissions_status_idx on public.spot_submissions (status);

alter table public.spot_submissions enable row level security;

-- A student sees and files only their own submissions, always as pending;
-- deciding them is the moderator's job (service role, via the API).
create policy "own spot_submissions select" on public.spot_submissions
  for select using (auth.uid() = submitter_id);
create policy "own spot_submissions insert" on public.spot_submissions
  for insert with check (
    auth.uid() = submitter_id
    and status = 'pending'
    and created_spot_id is null
  );
