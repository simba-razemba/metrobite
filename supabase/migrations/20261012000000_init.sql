-- MetroBite initial schema
-- Core entities: students, subway stations, food spots, favorites,
-- community reports, and meal plans. See docs/PROPOSAL.md and
-- docs/DATA_MODEL.md for the rationale behind field choices.

create extension if not exists "pgcrypto";

create type price_source as enum ('hand_checked', 'community', 'unknown');
create type spot_status as enum ('active', 'closed', 'flagged');
create type report_issue as enum ('closed', 'wrong_price', 'wrong_hours', 'wrong_address', 'other');
create type report_status as enum ('open', 'resolved', 'rejected');

-- One row per authenticated student, keyed to auth.users.
create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  name text not null,
  school text,
  weekly_budget_cents integer check (weekly_budget_cents >= 0),
  created_at timestamptz not null default now()
);

-- Seeded from the MTA subway stations open dataset.
create table public.subway_stations (
  id uuid primary key default gen_random_uuid(),
  gtfs_stop_id text not null unique,
  complex_id text,
  name text not null,
  lines text[] not null default '{}',
  borough text,
  latitude double precision not null,
  longitude double precision not null,
  created_at timestamptz not null default now()
);

create index subway_stations_complex_id_idx on public.subway_stations (complex_id);

-- Seeded from DOHMH restaurant inspections plus ~300 hand-checked spots.
-- Price is nullable: DOHMH data carries no price information, so most
-- rows start with price_source = 'unknown' and price search excludes them.
create table public.food_spots (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  cuisine text,
  typical_meal_price_cents integer check (typical_meal_price_cents >= 0),
  price_source price_source not null default 'unknown',
  address text,
  latitude double precision,
  longitude double precision,
  health_grade text,
  dietary_tags text[] not null default '{}',
  hours jsonb,
  dohmh_camis text unique,
  status spot_status not null default 'active',
  created_by uuid references public.profiles (id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index food_spots_status_idx on public.food_spots (status);
create index food_spots_price_idx on public.food_spots (typical_meal_price_cents);
create index food_spots_dietary_tags_idx on public.food_spots using gin (dietary_tags);

-- Precomputed walking distance between a spot and a station, filled by
-- the seed pipeline. Distance is a property of the pair, not the spot:
-- a single spot can be near several stations.
create table public.spot_station_distances (
  spot_id uuid not null references public.food_spots (id) on delete cascade,
  station_id uuid not null references public.subway_stations (id) on delete cascade,
  meters double precision not null check (meters >= 0),
  walk_minutes double precision not null check (walk_minutes >= 0),
  primary key (spot_id, station_id)
);

create index spot_station_distances_station_idx on public.spot_station_distances (station_id);

create table public.favorites (
  user_id uuid not null references public.profiles (id) on delete cascade,
  spot_id uuid not null references public.food_spots (id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (user_id, spot_id)
);

create table public.community_reports (
  id uuid primary key default gen_random_uuid(),
  spot_id uuid not null references public.food_spots (id) on delete cascade,
  reporter_id uuid not null references public.profiles (id) on delete cascade,
  issue report_issue not null,
  description text,
  status report_status not null default 'open',
  created_at timestamptz not null default now()
);

create index community_reports_spot_idx on public.community_reports (spot_id);
create index community_reports_status_idx on public.community_reports (status);

create table public.meal_plans (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  week_start_date date not null,
  created_at timestamptz not null default now(),
  unique (user_id, week_start_date)
);

create table public.meal_plan_entries (
  id uuid primary key default gen_random_uuid(),
  meal_plan_id uuid not null references public.meal_plans (id) on delete cascade,
  day_of_week smallint not null check (day_of_week between 0 and 6),
  meal_label text not null,
  spot_id uuid not null references public.food_spots (id) on delete restrict,
  created_at timestamptz not null default now()
);

create index meal_plan_entries_plan_idx on public.meal_plan_entries (meal_plan_id);

-- Row-level security: reference data (stations, spots, distances) is
-- public read; everything tied to a student is readable/writable only
-- by that student. Seed and moderation writes go through the service
-- role from the API, which bypasses RLS.

alter table public.profiles enable row level security;
alter table public.subway_stations enable row level security;
alter table public.food_spots enable row level security;
alter table public.spot_station_distances enable row level security;
alter table public.favorites enable row level security;
alter table public.community_reports enable row level security;
alter table public.meal_plans enable row level security;
alter table public.meal_plan_entries enable row level security;

create policy "public read subway_stations" on public.subway_stations
  for select using (true);

create policy "public read food_spots" on public.food_spots
  for select using (true);

create policy "public read spot_station_distances" on public.spot_station_distances
  for select using (true);

create policy "own profile select" on public.profiles
  for select using (auth.uid() = id);
create policy "own profile insert" on public.profiles
  for insert with check (auth.uid() = id);
create policy "own profile update" on public.profiles
  for update using (auth.uid() = id);

create policy "own favorites select" on public.favorites
  for select using (auth.uid() = user_id);
create policy "own favorites insert" on public.favorites
  for insert with check (auth.uid() = user_id);
create policy "own favorites delete" on public.favorites
  for delete using (auth.uid() = user_id);

create policy "own reports select" on public.community_reports
  for select using (auth.uid() = reporter_id);
create policy "own reports insert" on public.community_reports
  for insert with check (auth.uid() = reporter_id);

create policy "own meal_plans select" on public.meal_plans
  for select using (auth.uid() = user_id);
create policy "own meal_plans insert" on public.meal_plans
  for insert with check (auth.uid() = user_id);
create policy "own meal_plans update" on public.meal_plans
  for update using (auth.uid() = user_id);
create policy "own meal_plans delete" on public.meal_plans
  for delete using (auth.uid() = user_id);

create policy "own meal_plan_entries select" on public.meal_plan_entries
  for select using (
    exists (
      select 1 from public.meal_plans
      where meal_plans.id = meal_plan_entries.meal_plan_id
        and meal_plans.user_id = auth.uid()
    )
  );
create policy "own meal_plan_entries insert" on public.meal_plan_entries
  for insert with check (
    exists (
      select 1 from public.meal_plans
      where meal_plans.id = meal_plan_entries.meal_plan_id
        and meal_plans.user_id = auth.uid()
    )
  );
create policy "own meal_plan_entries delete" on public.meal_plan_entries
  for delete using (
    exists (
      select 1 from public.meal_plans
      where meal_plans.id = meal_plan_entries.meal_plan_id
        and meal_plans.user_id = auth.uid()
    )
  );
