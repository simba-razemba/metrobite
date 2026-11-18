-- Estimated price ranges for spots with no known price.
--
-- ~85% of Manhattan spots have no typical_meal_price_cents (the city's
-- inspection data has no prices). Rather than invent a number per spot,
-- this view derives a range per DOHMH cuisine from the spots whose price
-- *is* known (hand-checked chains, researched independents and student
-- submissions), so it improves automatically as more prices come in.
--
-- * Each business name counts once, so a 40-location chain doesn't
--   outweigh everything else in its cuisine.
-- * The range is the middle 50% of those prices (25th-75th percentile),
--   which ignores outliers like a single tasting-menu restaurant.
-- * A cuisine only gets an estimate when it's trustworthy: at least 10
--   known prices, and the top of the range no more than 3x the bottom
--   (Japanese, for example, spans $8 ramen to $50 omakase, so it's left
--   out). 'Other' / 'Not Listed' aren't real categories, so they're skipped.
--
-- Spots keep typical_meal_price_cents = null; an estimate is only ever
-- shown alongside, labelled "est.", and a real price always replaces it.

create view public.cuisine_price_estimates
with (security_invoker = true)
as
with per_business as (
  select
    cuisine,
    upper(name) as business,
    percentile_cont(0.5) within group (order by typical_meal_price_cents) as price_cents
  from public.food_spots
  where status = 'active'
    and typical_meal_price_cents is not null
    and cuisine is not null
    and cuisine not in ('Other', 'Not Listed/Not Applicable')
  group by cuisine, upper(name)
),
per_cuisine as (
  select
    cuisine,
    count(*) as sample_size,
    percentile_cont(0.25) within group (order by price_cents) as low_cents,
    percentile_cont(0.5) within group (order by price_cents) as typical_cents,
    percentile_cont(0.75) within group (order by price_cents) as high_cents
  from per_business
  group by cuisine
)
select
  cuisine,
  sample_size::integer as sample_size,
  round(low_cents)::integer as low_cents,
  round(typical_cents)::integer as typical_cents,
  round(high_cents)::integer as high_cents
from per_cuisine
where sample_size >= 10
  and high_cents <= 3 * low_cents;

comment on view public.cuisine_price_estimates is
  'Per-cuisine estimated meal price range (middle 50% of known prices) for spots with no price.';

grant select on public.cuisine_price_estimates to anon, authenticated;
