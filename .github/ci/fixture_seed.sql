-- A small, made-up data set so the database tests can run in CI without
-- downloading ~140k rows from NYC Open Data. Station names and coordinates are
-- the real MTA ones the tests look up; the food spots are invented
-- ("CI Test ..."). Distances use the same rule as app/seed/distances.py:
-- haversine metres, linked when <= 1200 m, walk minutes = metres / 80.

insert into public.subway_stations (gtfs_stop_id, complex_id, name, lines, borough, latitude, longitude) values
  ('635', '602', '14 St-Union Sq',        '{4,5,6,L,N,Q,R,W}', 'M', 40.734673, -73.989951),
  ('636', '603', 'Astor Pl',              '{6}',               'M', 40.730054, -73.991070),
  ('D17', '607', '34 St-Herald Sq',       '{B,D,F,M,N,Q,R,W}', 'M', 40.749567, -73.987950),
  ('128', '318', '34 St-Penn Station',    '{1,2,3}',           'M', 40.750373, -73.991057),
  ('A24', '614', '59 St-Columbus Circle', '{A,B,C,D,1}',       'M', 40.768296, -73.981736);

-- Hours in the shape app/search/hours.py stores ("weekly": Monday first).
create temporary table ci_hours (kind text primary key, hours jsonb);
insert into ci_hours values
  ('always', '{"source":"osm","raw":"24/7","weekly":[[[0,1440]],[[0,1440]],[[0,1440]],[[0,1440]],[[0,1440]],[[0,1440]],[[0,1440]]],"updated":"2026-11-23"}'),
  ('never',  '{"source":"osm","raw":"Mo-Su off","weekly":[[],[],[],[],[],[],[]],"updated":"2026-11-23"}');

-- 14 priced pizza places around Union Sq and Penn Station ($4.00-$10.50), so
-- the cuisine_price_estimates view (needs >= 10 businesses) has a Pizza row.
insert into public.food_spots (name, cuisine, typical_meal_price_cents, price_source, address, latitude, longitude, health_grade, hours)
select format('CI Test Pizza %s', i), 'Pizza', 400 + i * 50, 'hand_checked', format('%s Test Ave', i),
       case when i % 2 = 0 then 40.734673 else 40.750373 end + (i % 5) * 0.0006,
       case when i % 2 = 0 then -73.989951 else -73.991057 end + (i % 3) * 0.0006,
       'A', case when i % 3 = 0 then (select hours from ci_hours where kind = 'always') end
from generate_series(0, 13) as i;

-- Unpriced spots: Pizza ones get an estimate, the rest stay unknown.
insert into public.food_spots (name, cuisine, address, latitude, longitude, health_grade, hours) values
  ('CI Test Slice Shop',      'Pizza',    '1 Union Sq W',  40.735300, -73.990500, 'A', null),
  ('CI Test Penn Pizza',      'Pizza',    '2 W 33 St',     40.749900, -73.990200, 'A', null),
  ('CI Test Penn Diner',      'American', '3 W 32 St',     40.749500, -73.991800, 'B', null),
  ('CI Test Union Bakery',    'Bakery',   '4 E 15 St',     40.736000, -73.989200, 'A', (select hours from ci_hours where kind = 'never'));

-- Named so the dietary / cuisine matching tests have something to find.
insert into public.food_spots (name, cuisine, typical_meal_price_cents, price_source, address, latitude, longitude, health_grade, hours) values
  ('CI Test Halal Cart',   'Halal',      800, 'community',    '5 E 14 St',  40.734200, -73.990800, 'A', (select hours from ci_hours where kind = 'always')),
  ('CI Test Green Vegan',  'Vegan',     1150, 'hand_checked', '6 E 16 St',  40.736400, -73.990100, 'A', null),
  ('CI Test Veggie Bowl',  'Vegetarian', 950, 'hand_checked', '7 W 14 St',  40.735800, -73.992600, 'A', null),
  ('CI Test Night Owl',    'Chinese',    700, 'hand_checked', '8 W 13 St',  40.734900, -73.993100, 'A', (select hours from ci_hours where kind = 'never'));

insert into public.spot_station_distances (spot_id, station_id, meters, walk_minutes)
select spot_id, station_id, meters, meters / 80
from (
  select f.id as spot_id, s.id as station_id,
         2 * 6371000 * asin(sqrt(
           power(sin(radians(s.latitude - f.latitude) / 2), 2)
           + cos(radians(f.latitude)) * cos(radians(s.latitude))
             * power(sin(radians(s.longitude - f.longitude) / 2), 2)
         )) as meters
  from public.food_spots f cross join public.subway_stations s
) d
where meters <= 1200;

drop table ci_hours;
