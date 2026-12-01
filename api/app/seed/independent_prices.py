"""Backfill `typical_meal_price_cents` for hand-checked independent spots.

Unlike `hand_checked_prices.py` (national chains with one standardized menu),
these are independent NYC businesses researched individually in November
2026 against their own current menus, delivery listings (DoorDash/Uber Eats),
or recent press coverage of their pricing. A few names below (the dollar/
dollar-fifty pizza shops) are generic names that several unrelated DOHMH-
registered counters share -- NYC has long had a cluster of unrelated slice
shops that literally name themselves "$1.50 Pizza" or "99 Cent Pizza" as a
market category, not one chain with multiple locations. Treating same-name
rows the same way is reasonable for that category (their price *is* their
name), same as `hand_checked_prices.py` already does for real chains.

"Typical meal" here follows the same convention as the chain list: a
representative order (combo/multi-item), not the cheapest single item,
except for the dollar-slice shops where a slice is the standard order and
two slices is the realistic "meal."

Usage:
    uv run python -m app.seed.independent_prices

Matches by exact uppercase `name` as DOHMH stores it. Safe to rerun.

Prices under MIN_MEAL_CENTS ($4) are not applied, and a spot that already
has one is set back to unknown (it then shows the grey estimated range).
A December 2026 check found that most of them were one cheap item -- a
coffee, a single bun, one happy-hour oyster -- rather than a meal, e.g.
$3 at Balthazar. The researched numbers stay below as a record. The only
exception is DOLLAR_SLICE_SHOPS, where two slices really are the meal.
"""

from __future__ import annotations

import os
import sys

import psycopg

# Below this, a researched "typical meal" price was almost always a single
# cheap item, so it is treated as unknown instead (see module docstring).
MIN_MEAL_CENTS = 400

# Counters whose name is their slice price; two slices is the realistic meal.
DOLLAR_SLICE_SHOPS = frozenset(
    {
        "$1 PIZZA",
        "$1.50 DELICIOUS PIZZA",
        "$1.50 FRESH PIZZA",
        "$1.50 PIZZA SLICE",
        "1.50 FRESH PIZZA",
        "1.50 PIZZA",
        "1.50 PIZZA STORE",
    }
)


def is_plausible_meal_price(name: str, price_cents: int) -> bool:
    """True if this researched price can stand as a spot's typical meal."""
    return price_cents >= MIN_MEAL_CENTS or name in DOLLAR_SLICE_SHOPS


# name (as stored in food_spots.name) -> typical meal price, in cents.
PRICES: dict[str, int] = {
    # Dollar/dollar-fifty slice shops: price is a 2-slice order, the realistic
    # "meal" at a counter that sells by the slice. Researched Nov 2026: the
    # $1 NYC slice is functionally gone (2 Bros raised to $1.50-$2 in 2023);
    # surviving budget counters cluster at $1.50-$2/slice.
    "$1 PIZZA": 300,
    "$1.50 DELICIOUS PIZZA": 300,
    "$1.50 FRESH PIZZA": 300,
    "$1.50 PIZZA SLICE": 300,
    "1.50 FRESH PIZZA": 300,
    "1.50 PIZZA": 300,
    "1.50 PIZZA STORE": 300,
    "4 BOY 99 CENT PIZZA": 400,
    "99 CENTS FRESH SLICE PIZZA": 400,
    "99 CENTS MEGA PIZZA": 400,
    "99C PIZZA": 400,
    "2 BROS PIZZA": 499,
    # Independent fried-chicken mini-chain; combo prices vary $14-23 across
    # locations, used the lowest advertised combo (Chick 'n Slider Combo).
    "375 CHICKEN N FRIES": 1400,
    "375 CHICKEN N' FRIES": 1400,
    # Self-serve frozen yogurt, priced by weight (~$0.70/oz); typical filled
    # cup without toppings.
    "16 HANDLES": 830,
    # Hand-pulled noodle soup chain (Chinatown/Midtown), all soups $18.95.
    "1915 LANZHOU HAND PULLED NOODLES & DUMPLINGS": 1895,
    # Iconic kosher deli; hot pastrami sandwich $28.95 (Nov 2026 menu).
    "2ND AVE DELI": 2895,
    # Puerto Rican coffee mini-chain (6+ NYC locations); a latte.
    "787 COFFEE": 475,
    # Florentine panini chain, several NYC outposts; cheapest panino (Caprese).
    "ALL'ANTICO VINAIO": 1800,
    # Ramen chain (Chinatown/Midtown/Queens); their namesake bowl.
    "AJISEN RAMEN": 1600,
    # Halal fast-casual Mexican mini-chain; Adobo Burrito Bowl, consistent
    # across multiple locations' delivery menus.
    "ADOBO MEXICAN GRILL": 1099,
    # NYC-born hand-pulled-noodle chain (13+ locations); cheapest regular
    # noodle dish (Pork "Zha Jiang").
    "XI'AN FAMOUS FOODS": 1265,
    # NYC-born build-your-own salad chain; base Craft Your Own Salad.
    "CHOP'T": 1219,
    # NYC-born Mission-style taqueria chain; a burrito. Two DOHMH name
    # variants for the same chain.
    "DOS TOROS": 1079,
    "DOS TOROS TAQUERIA": 1079,
    # NYC bagel mini-chain; bagel with cream cheese.
    "APOLLO BAGELS": 500,
    # NYC bagel mini-chain; a breakfast sandwich (Plain Jane).
    "BLACK SEED BAGELS": 850,
    # NYC counter-slice mini-chain; two cheese slices.
    "LITTLE ITALY PIZZA": 900,
    # NYC-born taqueria mini-chain; two tacos (Al Pastor).
    "TACOMBI": 1300,
    # NYC coffee mini-chain (11 locations); a latte.
    "THINK COFFEE": 450,
    # NYC restaurant group; signature Lunch Market Plate (3 vegetables).
    "WESTVILLE": 1300,
    # NYC-born coffee mini-chain; an oat milk latte. Two DOHMH name variants.
    "BLANK STREET COFFEE": 465,
    "BLANK STREET": 465,
    # NYC-born French cafe chain; breakfast sandwich (price consistent
    # across multiple NYC locations).
    "MAMAN": 1400,
    # NYC-born juice/smoothie chain; cheapest smoothie (Smooth Strawberry).
    "JUICE GENERATION": 1275,
    # NYC-born coffee chain; a latte.
    "GREGORY'S COFFEE": 660,
    # NYC-born fast-casual grain-bowl chain; base build-your-own bowl.
    "DIG INN": 1250,
    # Coffee chain (Australian-style, many NYC locations); a flat white.
    "BLUESTONE LANE": 605,
    # NYC French cafe chain; a small latte.
    "LE CAFE COFFEE": 575,
    # NYC sandwich-shop chain; a representative hot sandwich (turkey).
    "LENWICH": 979,
    # NYC-born coffee chain; a latte.
    "BIRCH COFFEE": 375,
    # Iconic NYC bakery; a banana pudding cup.
    "MAGNOLIA BAKERY": 575,
    # NYC-born lobster-roll chain; the smallest (quarter-pound) roll.
    "LUKE'S LOBSTER": 2600,
    # NYC bagel chain ("#1 Bagel + Lox in NYC" per USA Today/Time Out);
    # a plain bagel with cream cheese, not their premium lox sandwich.
    "ZUCKER'S BAGELS & SMOKED FISH": 500,
    # West Village fish-and-chips shop; a fish order (usually with chips).
    "A SALT & BATTERY": 1395,
    # Lower Manhattan sushi spot; 2-roll lunch special (with soup/salad).
    "AKIMOTO SUSHI": 1395,
    # Chinatown Shanghainese spot open since 1963; 8 soup dumplings.
    "456 NEW SHANGHAI RESTAURANT": 875,
    # Harlem soul-food institution (since 1998); a fried-chicken entree
    # (The President Barack Obama), not the pricier chicken & waffles special.
    "AMY RUTH'S": 1495,
    # Famous NYC pizzeria; a regular slice + their signature artichoke slice.
    "ARTICHOKE BASILLE'S": 1090,
    # Washington Heights Thai restaurant; pad thai.
    "888 HUDSON THAI": 1695,
    # Washington Heights Ethiopian restaurant; cheapest full entree
    # (spicy misir wot), not the pricier combo platters.
    "ADDEY ABABA ETHIOPIAN CUISINE": 1900,
    # Chelsea fast-casual Chinese/Thai counter (338 9th Ave); a Vegetable
    # Roll, corroborated across three independent delivery/menu listings.
    "AARON'S CHINESE AND THAI": 275,
    # East Village tiny coffee shop (81 East 7th Street); an espresso,
    # corroborated across three independent secondhand listings since the
    # shop has no official pricing site.
    "ABRACO": 200,
    # UES Afghan restaurant (1448 1st Ave); Aush (a noodle soup),
    # confirmed directly on the restaurant's own current menu.
    "AFGHAN KEBAB HOUSE": 650,
    # UES gourmet market/prepared-foods counter (1513 1st Ave); Green
    # Gazpacho Soup, confirmed directly on the market's own current menu.
    "AGATA & VALENTINA": 799,
    # Midtown East Mediterranean restaurant (224 East 53rd Street);
    # French Fries side, confirmed directly on the restaurant's own
    # current menu -- the overall restaurant reads as a $30-50/person sit-
    # down spot, but this specific cheap side item is the typical-meal
    # figure per this project's budget-first convention.
    "ALI BABA MEDITERRANEAN CUISINE": 700,
    # UWS tea room (102 West 73rd Street); a scone, corroborated across
    # independent delivery listings for this location specifically (price
    # varies slightly by the chain's other NYC locations).
    "ALICE TEA CUP": 700,
    # UWS location (520 Amsterdam Ave) of a Brooklyn-born ice cream mini-
    # chain; a single scoop, corroborated via this location's own
    # delivery listing.
    "AMPLE HILLS CREAMERY": 825,
    # Midtown pizzeria (1697 Broadway), distinct DOHMH name from the
    # separate "ANGELO'S PIZZERIA" (117 West 57th Street, which sells
    # whole pies only); a cheese slice, confirmed via the restaurant's own
    # site and corroborated secondhand listings.
    "ANGELO'S PIZZA": 375,
    # Hell's Kitchen wine bar (510 West 52nd Street); an assortment of
    # olives, corroborated across three independent secondhand listings
    # since the bar has no official pricing page.
    "ARDESIA": 300,
    # FiDi Thai restaurant (20 John Street); Chicken Satay or Curry Puff
    # appetizer, corroborated across three independent delivery/menu
    # listings.
    "AROY DEE THAI KITCHEN": 700,
    # Upper West Side Jewish appetizing-store institution (famous for
    # pricier smoked fish); cheapest menu item, a plain Bagel & Butter,
    # corroborated across multiple independent secondhand menu listings
    # since the official site only shows retail/shipping prices, not
    # dine-in menu prices.
    "BARNEY GREENGRASS": 350,
    # East Village kosher-dairy diner/soup counter (since 1938); 12 oz
    # bowl of soup, corroborated across multiple independent secondhand
    # menu listings since the restaurant has no official pricing site.
    "B&H DAIRY": 500,
    # Chinatown/Lower East Side Vietnamese bakery/sandwich shop (198
    # Grand Street); the classic BBQ pork banh mi, corroborated across
    # multiple independent secondhand sources (Yelp, Allmenus,
    # Tripadvisor).
    "BANH MI SAIGON BAKERY": 450,
    # Old-school cheap Cantonese restaurant, Chinatown (67 Mott Street);
    # a Roast Pork rice plate, corroborated across two independent
    # secondhand menu listings confirming this address.
    "BIG WONG": 1095,
    # Harlem bagel shop (235 West 116th Street); a plain bagel, the
    # cheapest menu item, confirmed on the restaurant's own current
    # Toast ordering platform.
    "BO'S BAGELS": 203,
    # Midtown East generic slice shop (1038 1st Ave, Manhattan); a
    # regular cheese slice, confirmed via Yelp's posted menu.
    "BEST PIZZA ON 1ST.": 400,
    # SoHo French bakery counter (80 Spring Street, sister to the
    # Balthazar restaurant); a plain butter croissant, confirmed
    # directly on the bakery's own official menu site.
    "BALTHAZAR BAKERY": 550,
    # SoHo French brasserie (80 Spring Street); Homemade Donuts, confirmed
    # directly on the restaurant's own current menu -- overall an upscale
    # sit-down spot, but this is the cheapest confirmed item per this
    # project's budget-first convention. Distinct DOHMH name from the
    # adjacent "BALTHAZAR BAKERY" above (same address, separate business).
    "BALTHAZAR": 300,
    # Little Italy coal-oven pizzeria (191 Grand Street); 12" cheese
    # pizza, corroborated across two independent delivery-platform
    # listings.
    "BABY JOHN'S PIZZERIA": 2200,
    # Lower East Side Japanese cocktail bar (245 Eldridge Street); Nori
    # Chips, confirmed directly on the bar's own current food menu.
    "BAR GOTO": 600,
    # West Village Italian restaurant (113 Horatio Street); Pane e Olio
    # (focaccia, breadsticks, olive oil), confirmed directly on the
    # restaurant's own current menu -- overall a $31-50/person sit-down
    # spot, cheapest item used per this project's budget-first convention.
    "BARBUTO": 800,
    # Lower East Side Mexican/agave bar (253 Broome Street); hand-made
    # tortillas, confirmed directly on the restaurant's own current
    # dinner menu.
    "BARRIO CHINO": 300,
    # East Village pizzeria (59 1st Avenue); a cheese slice, corroborated
    # across two independent delivery-platform listings.
    "BASILICO PIZZERIA": 400,
    # Midtown Asian-inspired bakery/cafe (253 West 51st Street); a Cream
    # Puff, corroborated across two independent secondhand listings.
    "BIBBLE AND SIP": 390,
    # West Village pizzeria (69 7th Avenue South); a cheese slice,
    # confirmed directly on the restaurant's own current menu.
    "BLEECKER STREET PIZZA": 300,
    # East Village fried-chicken counter (94 Avenue C); a biscuit,
    # corroborated across two independent delivery-platform listings.
    "BOBWHITE COUNTER": 155,
    # West Village Mediterranean/Israeli restaurant (611 Hudson Street);
    # Za'atar Pita (2 pieces), corroborated across two independent
    # secondhand listings -- overall a $31-50/person sit-down spot,
    # cheapest item used per this project's budget-first convention.
    "BALABOOSTA": 400,
    # Little Italy Italian restaurant (55 East Houston Street, commonly
    # known as "Emilio's Ballato" though DOHMH registers it simply as
    # "BALLATO"); a Mista mixed house salad, corroborated across
    # independent aggregated menu listings.
    "BALLATO": 900,
    # East Village Italian restaurant, famous for tableside cheese-wheel
    # pasta; the signature Tonnarelli Cacio e Pepe.
    "CACIO & PEPE": 2600,
    # UES fine-dining French restaurant (Daniel Boulud); menu is
    # prix-fixe-dominant rather than priced per dish -- used a mid-range
    # entree price as the representative figure, not the $95 dinner
    # prix fixe or the $60-80 full entree range (flagged as an estimate).
    "CAFE BOULUD": 7500,
    # Lower East Side French cafe (26 East 60th Street, distinct DOHMH
    # name from the separate "LE BILBOQUET" and "FLEMING BY LE
    # BILBOQUET"); a croissant, corroborated across two independent
    # delivery-platform listings.
    "CAFE BILBOQUET": 500,
    # Midtown Szechuan restaurant (59 West 37th Street); Scallion
    # Pancakes, corroborated across two independent sources -- overall a
    # $30-50/person sit-down spot, cheapest item used per this project's
    # budget-first convention.
    "CAFE CHINA": 800,
    # East Village Tibetan restaurant (78 East 1st Street); a Paratha
    # bread, corroborated across two independent secondhand listings.
    "CAFE HIMALAYA": 375,
    # Nolita cafe (162 East Broadway, DOHMH address -- note some
    # secondhand sources instead describe a well-known Mott Street
    # location of the same name; only one Manhattan row under this exact
    # name exists in this data); an espresso, corroborated across two
    # independent delivery-platform listings.
    "CAFE GITANE": 375,
    # Nolita coffee shop (149 Elizabeth Street); an espresso, confirmed
    # directly on the shop's own official site.
    "CAFE INTEGRAL": 300,
    # Lower East Side Austrian restaurant (79 Orchard Street); a pretzel
    # with spreads (lunch), confirmed on the restaurant's own site and
    # corroborated via a delivery listing -- overall a $31-50/person
    # sit-down spot, cheapest item used per this project's budget-first
    # convention.
    "CAFE KATJA": 550,
    # UES vegan restaurant (386 3rd Avenue); Soup of the Day, confirmed
    # directly on the restaurant's own official site.
    "CANDLE CAFE": 1100,
    # UES old-school Italian restaurant (1382 1st Avenue); a Caesar
    # Salad, corroborated across two independent secondhand sources --
    # overall a $50+/person sit-down spot, cheapest confirmed item used
    # per this project's budget-first convention (flagged as a judgment
    # call since this is pricier than most budget-first exceptions).
    "CAMPAGNOLA": 1595,
    # Harlem bakery (186 East 116th Street); a plain croissant,
    # corroborated across two independent sources.
    "CAPRI BAKERY": 400,
    # Harlem Caribbean restaurant (280 Lenox Avenue); Mac and Cheese
    # (side), corroborated across two independent delivery-platform
    # listings.
    "CARIBBEAN STARR": 600,
    # East Village Michoacan-style taqueria (210 East 3rd Street); a
    # taco, confirmed directly on the restaurant's own official site and
    # corroborated via press coverage (Hell Gate, Forbes).
    "CARNITAS RAMIREZ": 500,
    # West Village British tearoom (110 Greenwich Avenue); a Scottish
    # Cheddar with Lettuce and Tomato cold sandwich, confirmed via the
    # restaurant's own Toast ordering page and corroborated via Menupages.
    "CARRY ON TEA & SYMPATHY": 900,
    # Midtown West sandwich/pizza counter (760 8th Avenue); a slice,
    # confirmed directly on the shop's own official site and corroborated
    # via Menupages.
    "CARVE UNIQUE SANDWICHES": 445,
    # Flatiron Michelin-starred Spanish restaurant (52 Irving Place,
    # exact DOHMH name includes the "/ BAR JAMON" suffix); Pan Con
    # Tomate, corroborated across two independent secondhand sources
    # (flagged exception -- no official menu page found) -- overall an
    # upscale sit-down spot, cheapest confirmed tapas item used per this
    # project's budget-first convention.
    "CASA MONO / BAR JAMON": 800,
    # East Village Japanese teahouse (230 East 9th Street); 2 Kind of
    # Pickles appetizer, corroborated across two independent secondhand
    # sources.
    "CHA-AN TEAHOUSE": 150,
    # UES/Lenox Hill dim sum restaurant (1134 1st Avenue); a steamed dim
    # sum item (e.g. Har Gow), corroborated across two independent
    # delivery-platform listings.
    "CHA DIM SUM CHINESE CUISINE": 799,
    # Nolita Cuban-Mexican cafe (17 Prince Street), famous for its
    # street-style grilled corn with chipotle mayo and cotija,
    # confirmed on the restaurant's own current menu.
    "CAFE HABANA": 695,
    # UWS French bistro; steak frites.
    "CAFE LUXEMBOURG": 5600,
    # East Village Moroccan restaurant (101 St Marks Place); a Hummus
    # mezze appetizer, confirmed on the restaurant's own online ordering
    # page.
    "CAFE MOGADOR": 950,
    # Greenwich Village historic cafe (since 1927, claims to have
    # introduced cappuccino to the US); a cappuccino.
    "CAFFE REGGIO": 375,
    # Greenwich Village upscale Italian-American restaurant; their famous
    # Spicy Rigatoni Vodka.
    "CARBONE": 3400,
    # Loisaida/East Village cheap Puerto Rican comfort-food institution;
    # arroz y habichuelas (rice and beans), corroborated across two
    # secondhand menu listings since the restaurant has no official site.
    "CASA ADELA": 650,
    # East Village cheap hot dog stand (hidden speakeasy behind it); a
    # basic Crif Dog, confirmed directly on the restaurant's own
    # current menu.
    "CRIF DOGS / PLEASE DON'T TELL": 475,
    # Harlem outpost of the upstate BBQ chain (also Brooklyn, Syracuse,
    # Rochester) -- treated as this project's one Manhattan location since
    # it's the only Harlem/Manhattan DOHMH entry; a Pork Slider, corroborated
    # across two independent menu-aggregator listings ($6.00-$6.50).
    "DINOSAUR BAR-B-QUE": 600,
    # Midtown Michelin-starred Korean restaurant (346 West 52nd Street);
    # Kimchi Trio appetizer, corroborated across three independent
    # secondhand listings.
    "DANJI": 1400,
    # East Village bagel shop (273 1st Avenue); a single bagel, confirmed
    # directly on the shop's own official site.
    "DAVID'S BAGELS": 175,
    # East Village cocktail bar (433 East 6th Street); popcorn,
    # corroborated across three independent secondhand sources -- overall
    # an $18-23/cocktail menu, cheapest confirmed food item used per this
    # project's budget-first convention.
    "DEATH & CO.": 600,
    # SoHo Spanish tapas cafe/market (408 Broome Street); Tortilla
    # Serrana, confirmed directly on the cafe's own official site and
    # corroborated via Tripadvisor.
    "DESPANA": 500,
    # Lower East Side bistro (180 Ludlow Street); Toast (brunch side),
    # corroborated across OpenTable, The Fork, and delivery listings --
    # overall a $50+/person sit-down spot, cheapest confirmed item used
    # per this project's budget-first convention.
    "DIRTY FRENCH": 500,
    # Lower East Side vegetable-focused restaurant (86 Allen Street,
    # distinct DOHMH name from the separate "LITTLE DIRT CANDY");
    # prix-fixe-only five-course tasting menu, confirmed directly on the
    # restaurant's own official site -- the tasting menu itself is the
    # "typical meal," same convention used for Eleven Madison Park.
    "DIRT CANDY": 11800,
    # Hell's Kitchen cafe (515 West 52nd Street); Bacon Egg & Cheese,
    # confirmed via the cafe's own Toast ordering page and corroborated
    # via delivery listings.
    "DOT'S CAFE": 1050,
    # Lower East Side cocktail bar (115 Allen Street, World's 50 Best);
    # Popcorn Chicken, corroborated across two independent secondhand
    # sources -- overall a $30-50/person menu, cheapest confirmed food
    # item used per this project's budget-first convention.
    "DOUBLE CHICKEN PLEASE": 1300,
    # Tribeca bakery/patisserie (179 Duane Street); a mini cupcake,
    # confirmed directly on the shop's own official site and
    # corroborated via Yelp/SinglePlatform.
    "DUANE PARK PATISSERIE": 300,
    # SoHo bistro/bar (since 1922); a Veggie Burger, confirmed directly on
    # the restaurant's own current dinner menu.
    "EAR INN": 1600,
    # Flatiron taqueria (20 West 23rd Street, first US location of the
    # Mexico City taco stand); a Chuleta (Hampshire pork) taco,
    # corroborated across three independent press sources (Tasting
    # Table, Time Out, Infatuation).
    "EL CALIFA DE LEON": 699,
    # Lower East Side/East Village pizzeria (174 Avenue B); a cheese
    # slice, corroborated across Tripadvisor and delivery-platform
    # listings.
    "ELEVEN B": 459,
    # Yorkville/UES Italian restaurant (1621 2nd Avenue); a soup
    # (Minestrone/Tortellini In Brodo/Stracciatella, all same price),
    # corroborated across Tripadvisor and Yelp/SinglePlatform -- overall
    # a $100-150/person sit-down spot, cheapest confirmed item used per
    # this project's budget-first convention.
    "ELIO'S": 800,
    # Flatiron Michelin 3-star restaurant (plant-based tasting menu);
    # prix-fixe-only, no a la carte -- the tasting menu itself is the
    # "typical meal." Corroborated across multiple menu-aggregator sites,
    # not confirmed directly on the restaurant's own site.
    "ELEVEN MADISON PARK": 38500,
    # Nolita small-plates New American restaurant; their signature shared
    # plate (ricotta dumplings) -- small-plates format has no single
    # "entree" price, used the most-cited signature dish.
    "ESTELA": 3200,
    # SoHo corner bar/cafe since 1847, one of NYC's oldest continuously
    # operating establishments; French Fries, confirmed directly on the
    # restaurant's own current food menu.
    "FANELLI CAFE": 1000,
    # Midtown fast-casual Mexican (245 West 46th Street, same brand has
    # NJ locations only, this is its sole NYC spot); Build Your Own
    # Tacos, corroborated across two independent delivery-platform
    # listings.
    "FOLKLORE ARTISANAL TACOS": 1199,
    # Midtown British fast-casual (31 West 52nd Street, a single current
    # location, expansion planned but not yet opened); Vegan Tofu Set
    # Fieldtray, confirmed via the restaurant's own Toast ordering page
    # and corroborated via press (nrn.com).
    "FARMER J": 1495,
    # Historic Little Italy bakery (195 Grand Street, since 1892); a
    # Cannolo Siciliano, confirmed directly on the bakery's own official
    # site and corroborated via delivery listings.
    "FERRARA'S": 650,
    # NoHo Thai restaurant (55 Bond Street, a second location exists in
    # Williamsburg, Brooklyn but this is the only Manhattan DOHMH row,
    # same precedent as Roberta's/Dinosaur Bar-B-Que); Calamari or Hat
    # Yai Fried Chicken (same price), corroborated across two
    # independent sources -- overall a $30-50/person menu, cheapest
    # confirmed small plate used per this project's budget-first
    # convention.
    "FISH CHEEKS": 1200,
    # UES seafood restaurant (1431 3rd Avenue, no other Manhattan DOHMH
    # row under this exact name found despite an unverified secondhand
    # mention of a second location); Fish Tacos, corroborated across two
    # independent sources -- overall a $30-80/person menu, cheapest
    # confirmed item used per this project's budget-first convention.
    "FLEX MUSSELS": 1800,
    # Historic FiDi tavern (54 Pearl Street, since 1762); a warm
    # baguette with herb butter and sea salt, confirmed directly on the
    # tavern's own official site and corroborated via Yelp.
    "FRAUNCES TAVERN": 600,
    # TriBeCa French brasserie (241 West Broadway, distinct DOHMH name
    # from the separate "FRENCHETTE BAKERY" locations); Pain Maison
    # (demi baguette, butter, radish), confirmed directly on the
    # restaurant's own official site and corroborated via Yelp --
    # overall a $31-50/person menu, cheapest confirmed item used per
    # this project's budget-first convention.
    "FRENCHETTE": 1200,
    # Gramercy-area pie shop (439 3rd Avenue, the famous flagship is in
    # Brooklyn but this is the only Manhattan DOHMH row, same precedent
    # as Roberta's/Dinosaur Bar-B-Que); a pie slice, confirmed directly
    # on the shop's own official site and corroborated via Menupages.
    "FOUR & TWENTY BLACKBIRDS": 600,
    # Chinatown, Manhattan Cantonese roast-meats institution (Bourdain
    # favorite); Roast Pork on Rice, confirmed directly on the
    # restaurant's own current menu page.
    "GREAT N.Y. NOODLETOWN": 950,
    # Chinatown dim sum restaurant (18 East Broadway); the cheapest
    # tier of steamed/fried dim sum items, confirmed directly on the
    # restaurant's own current menu.
    "GOLDEN UNICORN GOURMET": 589,
    # Iconic UWS hot dog stand; their own long-advertised "Recession
    # Special" combo (2 hot dogs + a tropical drink).
    "GRAY'S PAPAYA 72 BROADWAY": 750,
    # Little Italy old-school Italian restaurant (177 Mulberry St); Rice
    # Balls, corroborated across two independent menu-aggregator listings
    # that agree on this price.
    "GROTTA AZZURRA": 1395,
    # Inwood Spanish tapas bar (575 West 207th Street); Patatas Bravas,
    # corroborated across two independent secondhand listings.
    "GALICIA TAPAS": 900,
    # Historic Midtown steakhouse (228 West 52nd Street); a Baked
    # Potato, French Fries, or Sauteed Onions side (same price),
    # corroborated across two independent sources -- overall a
    # $39+/entree menu, cheapest confirmed side used per this project's
    # budget-first convention.
    "GALLAGHER'S": 900,
    # Little Italy Italian restaurant (161 Mulberry Street); Espresso
    # Tiramisu or New York Cheesecake (same price), confirmed directly
    # on the restaurant's own official site and corroborated via Yelp --
    # overall a $30-50/person menu, cheapest confirmed item used per
    # this project's budget-first convention.
    "GELSO & GRAND": 1200,
    # Financial District Italian restaurant (5 Gold Street); a Vongole
    # Cocktail (fresh clams), corroborated across two independent
    # sources -- overall a $31-50/person menu, cheapest confirmed item
    # used per this project's budget-first convention.
    "GIARDINO D'ORO": 1595,
    # SoHo bakery (180 Mulberry Street, a related "Goat Bakeshop
    # Newark" location exists in New Jersey but this is the only NYC
    # location found); a croissant, confirmed directly on the bakery's
    # own official site and corroborated via a delivery listing.
    "GOAT BAKESHOP": 290,
    # Two Bridges/Chinatown diner (123 Madison Street); a Chinatown Egg
    # Sando, corroborated across two independent delivery-platform
    # listings.
    "GOLDEN DINER": 1400,
    # Chinatown steamed-bun bakery (143 Mott Street, cash-only, no
    # official site); a plain steam bun, corroborated across two
    # independent secondhand sources (flagged exception) -- a
    # secondhand listing's "Sunset Park" tag appears to be a
    # listing-site error, not independently corroborated as a real
    # second location.
    "GOLDEN STEAMER": 80,
    # East Village cocktail bar/raw bar (134 1st Avenue); a Wild
    # Seawanhaka Oyster (each), corroborated across two independent
    # sources.
    "GOODNIGHT SONNY": 285,
    # SoHo burger counter (51 MacDougal Street); Cole Slaw, confirmed
    # directly on the shop's own official site -- cheapest confirmed
    # item on an otherwise $4.65-$17 menu.
    "HAMBURGER AMERICA": 300,
    # NoHo dosa counter (2 Astor Place; a second UWS location closed in
    # 2021 per press, only this one remains active); Classic Masala
    # Dosa, confirmed directly on the shop's own official site and
    # corroborated via Uber Eats.
    "HAMPTON CHUTNEY COMPANY": 1395,
    # East Village Vietnamese restaurant (119 Saint Marks Place); Summer
    # Rolls or Grilled Shishito Peppers (same price), confirmed directly
    # on the restaurant's own official menu.
    "HANOI HOUSE": 1300,
    # Hamilton Heights gastropub (3612 Broadway); Big Mozz Sticks,
    # corroborated across two independent delivery-platform listings.
    "HARLEM PUBLIC": 1200,
    # SoHo Japanese cake shop (465 West Broadway; a second Chelsea
    # location is now closed per Yelp, only this one remains active);
    # cheapest cake slice (Royal Milk Tea, Marron, or Strawberry
    # Mousse, all same price), confirmed directly on the shop's own
    # official site and corroborated via Yelp.
    "HARBS": 1500,
    # FiDi Italian/pizza spot (2 Gold Street; a second Battery Park
    # City location permanently closed September 2024 per press, only
    # this one remains active); Meatballs, corroborated across two
    # independent secondhand sources.
    "HARRY'S ITALIAN": 900,
    # Taiwanese beef-noodle shop (110 East 7th Street); Beef Noodle
    # Soup, corroborated across two independent delivery-platform
    # listings -- noodle soup is effectively the whole menu, so this is
    # the "typical meal," not a budget exception.
    "HO FOODS": 2350,
    # Tribeca New American restaurant (508 Greenwich Street); a Dressed
    # Egg small plate, corroborated across two independent sources --
    # overall a $31-50/person menu, cheapest confirmed item used per
    # this project's budget-first convention.
    "HOUSEMAN": 500,
    # Greenwich Village American cafe (447 Hudson Street); East Coast
    # Oysters (half-dozen) or Fried Egg & Cheese biscuit (same price),
    # corroborated across two independent sources -- overall a
    # $20-80/person menu, cheapest confirmed item used per this
    # project's budget-first convention.
    "HUDSON CLEARWATER": 1500,
    # Koreatown Korean vegetarian restaurant (shoes-off, floor seating);
    # a bibimbap.
    "HANGAWI": 2600,
    # Flatiron barbecue hall (30 W 26th St); Honey Butter Glazed Cornbread,
    # confirmed on two corroborating ordering platforms.
    "HILL COUNTRY BARBECUE MARKET": 500,
    # Chinatown, Manhattan old-school cheap Cantonese restaurant (since
    # 1968, cash-only, no official site); Young Chow Fried Rice,
    # corroborated across multiple independent secondhand menu
    # listings that agree on this price.
    "HOP KEE": 825,
    # NoHo Italian/Mediterranean restaurant (47 Bond Street, distinct
    # DOHMH name from the separate "IL BUCO ALIMENTARI & VINERIA");
    # Cestino di Pane (bread basket), corroborated across two
    # independent sources -- overall a $50-100/person menu, cheapest
    # confirmed item used per this project's budget-first convention.
    "IL BUCO": 500,
    # East Harlem Mexican-Italian fusion restaurant (118 East 116th
    # Street, distinct from the unrelated "Gnocchi on 9th"/"Gnocchi
    # House Bar" businesses); Huevos Rancheros or Huevos Con Chorizo
    # (same price), corroborated across two independent sources.
    "IL GNOCCHI": 800,
    # FiDi Thai comfort-food restaurant (80 Nassau Street); Vegetable
    # Spring Roll, corroborated across two independent sources.
    "IMM THAI": 900,
    # NoHo French-Vietnamese restaurant (430 Lafayette Street); Fried
    # Spring Rolls, corroborated across two independent sources --
    # overall a $50-100/person menu, cheapest confirmed appetizer used
    # per this project's budget-first convention.
    "INDOCHINE": 1100,
    # South Street Seaport American/pizza restaurant (70 South Street);
    # a bread basket, corroborated across two independent sources.
    "INDUSTRY KITCHEN": 900,
    # Midtown East izakaya (164 East 56th Street); Gizzard or Heart
    # yakitori skewer (same price), corroborated across two independent
    # sources -- overall a $50-100/person menu, cheapest confirmed item
    # used per this project's budget-first convention.
    "IZAKAYA TORIBAR": 500,
    # West Village Italian restaurant; a pasta main (Pici con Pesto).
    # Priced from third-party menu aggregators, not the restaurant's
    # own site -- flagged as an estimate.
    "I SODI": 3000,
    # Lower East Side ramen shop (chef Ivan Orkin); the Tokyo Shio ramen,
    # confirmed directly on the restaurant's own current menu (updated
    # from an earlier delivery-platform estimate).
    "IVAN RAMEN": 2000,
    # Midtown Michelin-starred modern Indian restaurant; the two-course
    # lunch prix fixe, confirmed directly on the restaurant's own
    # current menu.
    "INDIAN ACCENT": 4700,
    # SoHo steakhouse (Il Mulino group); the lunch prix fixe, confirmed
    # directly on the restaurant's own current menu.
    "IL MULINO PRIME": 3900,
    # Midtown Southern Italian fine dining restaurant (across from MoMA);
    # a primi pasta course (ravioli with winter squash), confirmed
    # directly on the restaurant's own current menu.
    "IL GATTOPARDO": 4400,
    # Times Square Japanese nama-donut shop; the NY BLT sandwich,
    # confirmed directly on the restaurant's own current catering/menu
    # PDF.
    "I'M DONUT?": 1295,
    # Flatiron Michelin-starred Indian fine dining restaurant; the
    # 2-course lunch prestige menu, confirmed directly on the
    # restaurant's own current menu.
    "JUNOON": 4300,
    # West Village seafood/American restaurant; the lobster roll,
    # confirmed directly on the restaurant's own current dinner menu.
    "JEFFREY'S GROCERY": 3900,
    # UES French brasserie; the Prime Steak Frites, confirmed directly
    # on the restaurant's own current menu.
    "JACQUES BRASSERIE": 6200,
    # West Village American bistro; the JL Burger, confirmed directly
    # on the restaurant's own current dinner menu.
    "JOSEPH LEONARD": 2800,
    # Tribeca Michelin 3-star Korean restaurant; the Signature tasting
    # menu, confirmed directly on the restaurant's own current menu.
    "JUNGSIK": 33500,
    # Columbus Circle Michelin 3-star French restaurant (Jean-Georges
    # Vongerichten); prix-fixe-only -- the dinner tasting menu itself
    # is the "typical meal," not a single dish.
    "JEAN-GEORGES": 29800,
    # Iconic UES burger bar; their famous cheeseburger.
    "JG MELON": 1400,
    # Classic Theater District American restaurant; a representative
    # mid-range entree (several cluster around this price).
    "JOE ALLEN": 2800,
    # Chinatown, Manhattan Shanghainese soup-dumpling institution
    # (world-famous for popularizing xiao long bao in NYC); 8-piece
    # Pork Meat Soup Dumplings, corroborated across multiple
    # independent secondhand delivery/menu listings since no official
    # pricing page was found.
    "JOE'S SHANGHAI RESTAURANT": 1595,
    # UWS ramen shop (462 Amsterdam Ave, DOHMH name distinguishes it from
    # the unrelated multi-location "JIN RAMEN" rows elsewhere); Crispy
    # Chicken Gyoza Dumplings (6pc), confirmed directly on the restaurant's
    # own current ordering site.
    "JIN RAMEN UWS": 1400,
    # East Village Italian restaurant (302 East 12th Street); the
    # Butter Sauce pasta, confirmed on the restaurant's own current
    # menu.
    "JOHN'S OF 12TH STREET": 1195,
    # West Village coal-fired pizzeria (since 1929, 278 Bleecker St); the
    # 14" "John's Original" cheese pizza, confirmed directly on the
    # restaurant's own current menu.
    "JOHN'S PIZZERIA": 2200,
    # West Village Michelin-starred Korean restaurant (679 Greenwich
    # Street); Gochujang Bokum, confirmed via the restaurant's own
    # ordering platform and corroborated via a second source -- overall
    # a $31-50/person menu, cheapest confirmed item used per this
    # project's budget-first convention.
    "JEJU NOODLE BAR": 1200,
    # UES British gastropub (401 East 76th Street); English Pea Soup,
    # confirmed directly on the restaurant's own official site.
    "JONES WOOD FOUNDRY": 1000,
    # West Village bar (159 West 10th Street, NYC's oldest continuously
    # operating gay bar, cash-only); a hot dog, corroborated across two
    # independent sources.
    "JULIUS'": 300,
    # Historic Midtown steakhouse (est. 1885); their signature mutton chop
    # dinner entree, confirmed directly on the restaurant's own menu page.
    "KEENS STEAKHOUSE": 7300,
    # Lower East Side Jewish deli (est. 1888), NYC institution; the
    # Katz's Pastrami sandwich, confirmed directly on the restaurant's
    # own current menu. Two NYC locations.
    "KATZ'S DELICATESSEN": 3095,
    # East Village Michelin-starred sushi restaurant; the Sushi Special
    # (8 pieces + a chef's roll), confirmed directly on the
    # restaurant's own current menu.
    "KANOYAMA": 5500,
    # UES Japanese restaurant inside the Gagosian gallery space at the
    # Guggenheim; the Chef's Tasting Menu, confirmed directly on the
    # restaurant's own current menu.
    "KAPPO MASA": 35000,
    # East Village Momofuku Caribbean fine-dining restaurant (8 Extra
    # Place, exact DOHMH name includes the "/ BAR KABAWA" suffix);
    # prix-fixe-only three-course tasting menu, confirmed directly on
    # the restaurant group's own official site -- the tasting menu
    # itself is the "typical meal," same convention as Eleven Madison
    # Park/Dirt Candy.
    "KABAWA / BAR KABAWA": 15000,
    # West Village cocktail bar (531 Hudson Street); Delicious
    # Cucumbers, confirmed directly on the bar's own official site.
    "KATANA KITTEN": 1000,
    # NoMad conveyor-belt sushi restaurant (276 5th Avenue); Aburi
    # Salmon Mayo Nigiri, corroborated across two independent sources.
    "KAITEN ZUSHI NOMAD": 450,
    # Hell's Kitchen Mediterranean restaurant (852 9th Avenue); choice
    # of one tapas (8 oz), corroborated across two independent sources
    # and partially confirmed via the restaurant's own site's
    # happy-hour tapas price.
    "KASHKAVAL GARDEN": 900,
    # Garment District Pakistani/Indian halal restaurant (478 9th
    # Avenue); a Vegetable Samosa (one piece), corroborated across two
    # independent sources.
    "KASHMIR 9": 199,
    # Midtown Greek restaurant (19 West 44th Street); a single spread
    # (any variety), confirmed directly on the restaurant's own
    # official site -- overall a $42.95+ prix-fixe-leaning menu,
    # cheapest confirmed a la carte item used per this project's
    # budget-first convention.
    "KELLARI TAVERNA": 1295,
    # East Village izakaya (25 St Marks Place, cash-only); a Kawa
    # (chicken skin) skewer, corroborated across two independent
    # sources.
    "KENKA": 300,
    # Lower East Side Greek restaurant; the lamb chops, confirmed
    # directly on the restaurant's own current menu.
    "KIKI'S": 3125,
    # Greek grill/rotisserie spot, Lower East Side (121 Division Street,
    # distinct business from "Kiki's" above); a pork or chicken
    # souvlaki stick, corroborated across two independent secondhand
    # sources.
    "KIKI'S GRILL & ROTISSERIE (#2)": 300,
    # Hell's Kitchen Michelin-starred Korean skewer restaurant; the
    # tasting menu, confirmed directly on the restaurant's own current
    # menu.
    "KOCHI": 14500,
    # Flatiron upscale Greek restaurant; the black sea bass, confirmed
    # directly on the restaurant's own current menu. Two NYC locations.
    "KYMA": 4400,
    # Lower East Side bialy bakery (over 100 years old); single plain
    # bialy, confirmed directly on the restaurant's own current menu
    # page.
    "KOSSAR'S BAGELS & BIALYS": 195,
    # Financial District Neapolitan pizzeria (77 Fulton Street); the
    # Montanarine fried-dough starter, confirmed on the restaurant's
    # own current menu as its cheapest item.
    "KESTE": 900,
    # Flatiron French bistro (249 Park Avenue South); a croissant,
    # corroborated across two independent sources.
    "L'EXPRESS": 500,
    # Midtown West French bistro (48 West 55th Street); a small bowl of
    # soup, corroborated across two independent sources -- overall a
    # $31-50/person menu, cheapest confirmed item used per this
    # project's budget-first convention.
    "LA BONNE SOUPE": 700,
    # SoHo chocolate shop (156 Prince Street; the official site's
    # current store-locator lists only this one NYC location despite a
    # reported second Flatiron storefront that doesn't appear to have
    # materialized); a single chocolate mousse, confirmed directly on
    # the brand's own official site and corroborated via Yelp.
    "LA BURDICK CHOCOLATE": 550,
    # UWS Cuban-Chinese restaurant (130 West 72nd Street); Chicken
    # Noodle Soup (small/16oz), corroborated across two independent
    # delivery-platform sources.
    "LA CARIDAD 72": 600,
    # UES French restaurant (29 East 61st Street; "Omar's at La Goulue"
    # is a related late-night concept at the same address, not a
    # separate location); Oeufs mimosa (deviled eggs), confirmed
    # directly on the restaurant's own official site -- overall a
    # $50+/person menu, cheapest confirmed item used per this project's
    # budget-first convention.
    "LA GOULUE": 1200,
    # Midtown French brasserie/steakhouse (145 West 53rd Street, exact
    # DOHMH name includes the "AND KAISEKI ROOM" suffix; a related
    # restaurant group operates other differently-named concepts --
    # Boucherie Union Square, Boucherie West Village, Petite Boucherie
    # -- not duplicates of this one); Palourdes (raw clams, per piece),
    # corroborated across two independent sources.
    "LA GRANDE BOUCHERIE AND KAISEKI ROOM": 350,
    # SoHo French bistro (53 Howard Street, inside the Roman and
    # Williams Guild); Eggs Mimosa, corroborated across two independent
    # sources -- overall a $31-50/person menu, cheapest confirmed item
    # used per this project's budget-first convention.
    "LA MERCERIE": 400,
    # Nolita pizzeria claiming to be America's first (est. 1905); the
    # Original Margherita, large 16" size -- consistent across sources.
    "LOMBARDI'S": 2450,
    # Midtown Michelin 3-star seafood restaurant (chef Eric Ripert);
    # prix-fixe-only at dinner -- the four-course dinner is the "typical
    # meal," sourced from recent (Nov 2025) press coverage, not the
    # restaurant's own site.
    "LE BERNARDIN": 21800,
    # West Village Italian restaurant; the spaghetti, confirmed on the
    # restaurant's own current menu.
    "L'ARTUSI": 2700,
    # Upper East Side Italian restaurant (open since 1982); Spaghetti Alle
    # Vongole, from aggregator listings consistent with their other pasta
    # pricing.
    "LUSARDI'S RESTAURANT": 2900,
    # SoHo French restaurant; the Halibut Beurre Blanc, a representative
    # a la carte entree -- the restaurant's own site shows no price-bearing
    # menu page, so this is corroborated across multiple independent
    # sources (menu also offers a $220-240 prix fixe at dinner).
    "LE COUCOU": 5100,
    # Hudson Yards/Hell's Kitchen New American restaurant; the Heritage
    # Chicken, confirmed directly on the restaurant's own current dinner
    # menu.
    "LEGACY RECORDS": 4200,
    # Rockefeller Center French brasserie; Steak Frites (NY strip),
    # confirmed directly on the restaurant's own current dinner menu.
    "LE ROCK": 6000,
    # NoHo French brasserie & bakery (Lafayette Grand Cafe & Bakery);
    # Skirt Steak Au Poivre, confirmed directly on the restaurant's own
    # current dinner menu.
    "LAFAYETTE": 4500,
    # East Village Italian restaurant; Steak Lavagna (marinated beef
    # tenderloin), confirmed directly on the restaurant's own current
    # dinner menu.
    "LAVAGNA": 4900,
    # Midtown East Australian-style cafe; the Buttermilk Pancakes,
    # confirmed directly on the restaurant's own current menu.
    "LITTLE COLLINS": 2100,
    # Midtown Michelin-starred French restaurant (chef Daniel Boulud),
    # near Grand Central; dinner is prix-fixe only -- the three-course
    # prix fixe, confirmed directly on the restaurant's own current menu.
    "LE PAVILLON": 14500,
    # NoLita Thai restaurant; the Pad Thai, confirmed directly on the
    # restaurant's own current menu.
    "LOVELY DAY": 1500,
    # West Village cash-only diner institution; basic Fried Egg
    # sandwich, corroborated across multiple independent secondhand
    # menu listings since there's no official site.
    "LA BONBONNIERE": 425,
    # Washington Heights, Manhattan Dominican bakery/diner; the cheapest
    # confirmable item is the trio de pastelitos (cheese, chicken, beef),
    # confirmed via the restaurant's own delivery-platform ordering pages.
    "LA FLOR DE BROADWAY": 695,
    # Greenwich Village bistro; the famous Black Label Burger, confirmed
    # on the restaurant's own current dinner menu.
    "MINETTA TAVERN": 3800,
    # Central Park South upscale Italian seafood (chef Michael White);
    # Tagliatelle (maitake mushroom, rosemary, taleggio), a representative
    # mid-range pasta main -- confirmed on the restaurant's own current
    # menu (Primi range $23-$82, this is the mid-range choice, not an
    # endpoint).
    "MAREA RESTAURANT": 4100,
    # East Village Irish ale house (NYC's oldest continuously operating
    # bar, since 1854); a Burger, sourced from a search result that itself
    # drew directly on the bar's own current menu page.
    "MCSORLEY'S OLD ALE HOUSE": 1000,
    # Chinatown (45 Mott St, chef Danny Bowien); Mapo Tofu, a representative
    # shareable main -- note this is the current pop-up-inside-Cha Kee
    # incarnation of the restaurant (the original LES location closed
    # years ago); price from a DoorDash delivery listing, not an official
    # site menu.
    "MISSION CHINESE FOOD / BASEMENT": 2200,
    # Danny Meyer's Roman trattoria (relocated from the Gramercy Park
    # Hotel, which is closed for renovation); Tonnarelli a Cacio e Pepe,
    # corroborated across two independent aggregator searches ($16-$17).
    "MAIALINO / VICINO": 1700,
    # West Village cheap no-frills Italian trattoria; spaghetti alla
    # chitarra, corroborated across two independent menu-aggregator
    # listings since the restaurant has no official pricing site.
    "MALATESTA TRATTORIA": 1400,
    # Midtown cheap Cuban-Dominican lunch counter (136 West 46th
    # Street); an empanada (cheese, chicken, or beef), confirmed on
    # the restaurant's own site as its cheapest item.
    "MARGON RESTAURANT": 300,
    # Upper East Side pizzeria (965 Lexington Ave, Manhattan); a regular
    # cheese slice, confirmed on two corroborating ordering platforms.
    "MARIELLA PIZZA": 599,
    # Harlem French-Senegalese restaurant (341 Saint Nicholas Avenue);
    # marinated olives (happy-hour menu), confirmed directly on the
    # restaurant's own official site (single-source exception -- no
    # WebSearch available this round to corroborate).
    "MAISON HARLEM": 800,
    # Financial District bakery (225 Liberty Street); a croissant,
    # confirmed via Yelp's menu listing.
    "MAH ZE DAHR BAKERY": 540,
    # Upper West Side pickle-themed restaurant (2309 Broadway); the
    # pickle appetizer, confirmed via a Toast ordering page.
    "MAISON PICKLE": 800,
    # FiDi steakhouse (261 Water Street); the Sizzling Canadian Bacon
    # appetizer, confirmed on Yelp's menu listing.
    "MARK JOSEPH STEAKHOUSE": 1400,
    # Lower East Side vegan Thai restaurant (215 East Broadway); Pumpkin
    # Hummus, confirmed on the restaurant's own site.
    "MAY KAIDEE": 1400,
    # Chinatown bakery (41 Mott Street); a roast pork bun, confirmed on
    # Yelp's menu listing.
    "MEI LAI WAH": 275,
    # Lower East Side Lebanese spot (403 Grand Street); a zaatar
    # manousheh, confirmed via DoorDash/ezCater listings.
    "MANOUSHEH": 600,
    # West Village hand-roll bar (33 Carmine Street); shishito peppers,
    # confirmed on Yelp's menu listing.
    "NAMI NORI": 1300,
    # Greenwich Village Jamaican restaurant (70 West 3rd Street); a beef
    # patty, confirmed via a DoorDash listing.
    "NEGRIL VILLAGE": 800,
    # Tribeca dive bar (1 Lispenard Street); a hamburger, confirmed
    # across two independent menu-aggregator listings.
    "NANCY WHISKEY PUB": 700,
    # Nolita Italian trattoria (178 Mulberry Street); Mozzarella in
    # Carrozza, confirmed via a DoorDash listing.
    "MARCELLINO": 1400,
    # Koreatown karaoke lounge/kitchen (11 West 32nd Street); the Maru
    # Bulgogi Burger with fries, confirmed via Uber Eats/Yelp listings.
    "MARU": 1200,
    # Inwood Dominican restaurant (247 Dyckman Street); Sancocho,
    # confirmed via a DoorDash listing.
    "MAMAJUANA CAFE": 1400,
    # East Village Thai restaurant (1132 1st Avenue); crispy vegetable
    # rolls, confirmed via an ezCater listing.
    "MARWIN": 1095,
    # East Village cocktail bar (649 East 9th Street); a hot dog,
    # confirmed on Yelp's menu listing.
    "MACE": 500,
    # West Village Indian restaurant (154 Bleecker Street); a vegetable
    # samosa, confirmed via a DoorDash listing.
    "MADAM JI": 600,
    # East Village Vietnamese restaurant (212 East 10th Street); Nem
    # Nuong Cuon, confirmed on Yelp's menu listing.
    "MADAME VO'S": 1400,
    # Greenwich Village Italian restaurant (102 MacDougal Street); Aglio
    # Olio e Peperoncino, confirmed on Yelp's menu listing.
    "MAESTRO": 2350,
    # Murray Hill sushi spot (160 East 28th Street); a California roll,
    # confirmed via a menupages listing.
    "MAGURO SUSHI": 795,
    # East Village seafood bar (162 Avenue B, distinct from the separate
    # "Pho Maiden Lane" at a different address); a salad, confirmed on
    # Yelp's menu listing.
    "MAIDEN LANE": 1000,
    # West Village Italian restaurant (753 Washington Street); Finocchi e
    # Parmigiano, confirmed via an Uber Eats listing.
    "MALAPARTE": 1900,
    # Upper East Side French restaurant atop One World Trade's uptown
    # sibling (28 Liberty Street); the weekend two-course prix-fixe
    # lunch, the cheapest confirmable meal at this fine-dining venue,
    # confirmed on the restaurant's own site.
    "MANHATTA": 6500,
    # SoHo restaurant (130 Prince Street); cream biscuits with country
    # ham, confirmed on Yelp/The Infatuation.
    "MANUELA": 1600,
    # TriBeCa restaurant (134 Reade Street); Chili Lobster Roll,
    # confirmed on Yelp's menu listing.
    "MARC FORGIONE": 2000,
    # Times Square resort restaurant (560 7th Avenue); Cheeseburger in
    # Paradise, confirmed via an Uber Eats listing.
    "MARGARITAVILLE": 2299,
    # Greenwich Village restaurant (54 Carmine Street); Old Bay Spiced
    # Fries, confirmed on Yelp's menu listing.
    "MARKET TABLE": 1500,
    # Upper West Side restaurant (1018 Amsterdam Avenue); a Margherita
    # pizza, confirmed via its own ordering page/DoorDash.
    "MARLOW BISTRO": 1400,
    # Upper East Side restaurant (1022 Lexington Avenue); Deviled Eggs
    # with Caviar-Beet, confirmed on the restaurant's own site.
    "MARLOW EAST": 2500,
    # Hell's Kitchen French restaurant (630 9th Avenue); French Onion
    # Soup, confirmed on the restaurant's own site/Yelp.
    "MARSEILLE": 1600,
    # Greenwich Village Japanese restaurant (546 Laguardia Place, since
    # 1991); a Yakko appetizer, confirmed on the restaurant's own site.
    "MARUMI": 350,
    # Upper East Side Italian restaurant (1483 First Avenue); Tiramisu,
    # confirmed on the restaurant's own site.
    "MARUZZELLA": 1200,
    # Midtown location of the national Mastro's steakhouse chain (1285
    # Avenue of the Americas, its sole Manhattan location); Oysters on
    # the Half Shell (small plate), confirmed on the restaurant's own
    # menu and corroborated by delivery-platform listings.
    "MASTRO'S STEAKHOUSE": 900,
    # Upper East Side sushi spot (411 East 70th Street); a California
    # roll, confirmed via menupages.
    "MATSU SUSHI": 700,
    # Upper East Side Mexican restaurant (1191 1st Avenue, chef Richard
    # Sandoval); housemade churros, confirmed on Yelp/OpenTable.
    "MAYA": 1400,
    # Upper East Side Mexican restaurant (316 East 86th Street); the
    # cheapest guacamole/nachos/queso tier, confirmed via menupix/Yelp.
    "MAZ MEZCAL": 1295,
    # Upper East Side Italian restaurant (1260 2nd Avenue); Bruschetta,
    # confirmed via DoorDash/Yelp listings.
    "MEDITERRANEO": 1900,
    # Chinatown bakery (26 Pell Street, since 1967); a plain or
    # pineapple bun, confirmed via menu-collector listings.
    "MEE SUM CAFE": 90,
    # Lower East Side Bulgarian bar (113 Ludlow Street); French fries,
    # confirmed via restaurantguru.
    "MEHANATA": 600,
    # Chinatown bakery (125 Mott Street); a plain or pineapple bun,
    # confirmed via allmenus/mapquest listings.
    "MANNA HOUSE": 90,
    # Two Bridges/Chinatown bakery (27 Catherine Street); a cocktail
    # bun, the cheapest actual food item (a listed hot coffee is cheaper
    # but doesn't satisfy this project's typical-meal convention),
    # confirmed via menupix/wanderlog listings.
    "MANNA ONE": 150,
    # Upper West Side restaurant (225 Columbus Avenue); Brie Sur Toast,
    # confirmed on Yelp's menu listing.
    "MANNY'S BISTRO": 1600,
    # Washington Heights Spanish restaurant (4161 Broadway); Ensalada
    # Manolo or Caldo Gallego, confirmed via allmenus.
    "MANOLO TAPAS RESTAURANT": 500,
    # Upper East Side coffee shop (1592 3rd Avenue); a croissant or
    # standard muffin, confirmed via the shop's own site/Yelp.
    "MARATHON COFFEE": 500,
    # Murray Hill/Midtown East Indian restaurant (64 East 34th Street);
    # garlic naan, confirmed via DoorDash/Yelp.
    "MASALA KING": 500,
    # Greenwich Village Indian restaurant (194 Bleecker Street);
    # samosas, confirmed via DoorDash/menupages.
    "MASALA TIMES": 1200,
    # Flatiron/NoMad restaurant (45 East 30th Street, opened 2010);
    # wings or deviled eggs, confirmed via pricelisto/DoorDash.
    "MASON JAR": 1000,
    # Flatiron Russian restaurant (41 East 20th Street); a pirozhok,
    # confirmed via allmenus/the restaurant's own site -- part of an
    # international restaurant group (Ginza Project) but this is its
    # only Manhattan location.
    "MARI VANNA": 720,
    # Flatiron restaurant (238 Madison Avenue, part of the La Sirene
    # group); Salade du marche, confirmed on the restaurant's own site
    # -- distinct concept/address from its sibling restaurants under
    # different names, not a duplicate location.
    "MARGAUX BY LA SIRENE": 1300,
    # Lower East Side bar (66 Rivington Street); a hot pretzel with
    # mustard, confirmed via mapquest listings.
    "MARSHALL STACK": 500,
    # Hell's Kitchen Japanese restaurant (783 9th Avenue); corn ribs,
    # confirmed on the restaurant's own site/Yelp.
    "MANHATTO": 1400,
    # East Village Irish pub (32 Avenue A); a Caesar salad or Buffalo
    # chicken tenders, confirmed via allmenus.
    "MARY O'S": 600,
    # Lower East Side pub (146 Orchard Street); chips and guacamole or
    # fried cheese curds, confirmed on the restaurant's own site.
    "MARY'S": 1400,
    # Morningside Heights restaurant (1239 Amsterdam Avenue, exact
    # DOHMH name "Masawa" though the business brands itself "Massawa");
    # Asa Sambusa, confirmed via menupages.
    "MASAWA": 1000,
    # TriBeCa restaurant (134 West Broadway); Bruschetta al Pomodoro,
    # confirmed on the restaurant's own site -- unrelated ownership from
    # the similarly-named Max Soha/Max Caffe (Morningside Heights).
    "MAX RESTAURANT": 1600,
    # Morningside Heights restaurant (1274 Amsterdam Avenue); Bruschetta
    # Al Pomodoro or Roasted Garlic Crostini, confirmed on the
    # restaurant's own site.
    "MAX SOHA": 1195,
    # Chinatown noodle shop (68 Mott Street, the Manhattan outpost of a
    # chain whose other two locations are in Flushing, Queens -- so this
    # is its only Manhattan location); 1-Topping Noodle Soup, confirmed
    # via Yelp/Uber Eats listings.
    "MAXI'S NOODLE 3": 1528,
    # East Village Thai restaurant (58 East 1st Street); a vegetable
    # spring roll, confirmed on the restaurant's own site/Yelp.
    "MAY REE": 1100,
    # Chinatown counter (190 Hester Street); pork chop, chicken, or beef
    # over rice, confirmed via DoorDash.
    "MAY WAH FAST FOOD": 750,
    # East Village restaurant (304 East 6th Street); a salsa trio,
    # confirmed via the restaurant's own site/menupages.
    "MAYA MEZCAL": 1200,
    # East Village taqueria (115 Avenue A); a bean, rice, and cheese
    # burrito, confirmed via DoorDash/the restaurant's own site.
    "MAYA TAQUERIA": 925,
    # East Harlem snack bar (2267 2nd Avenue); an elote, confirmed via
    # DoorDash.
    "MAYA'S SNACK BAR": 600,
    # Midtown build-your-own-bowl restaurant (666 6th Avenue); the base
    # bowl, confirmed via allmenus.
    "MAZETE": 1095,
    # Greenwich Village Ethiopian restaurant (124 MacDougal Street); a
    # 2-piece sambosa, confirmed via menupages.
    "MESKEREM": 650,
    # Upper East Side Italian restaurant (1295 3rd Avenue); a Tricolore
    # salad, confirmed via allmenus.
    "MEZZALUNA": 1200,
    # Battery Park City restaurant (375 South End Avenue); feta fries,
    # confirmed on the restaurant's own site.
    "MEZZE ON THE RIVER": 1600,
    # Washington Heights Dominican/Spanish restaurant (1552 Saint
    # Nicholas Avenue); fried fish fillet, confirmed via the
    # restaurant's own site.
    "MI CASA RESTAURANT CON NCY": 1360,
    # Washington Heights deli (1608 Saint Nicholas Avenue); quesadillas,
    # confirmed via DoorDash.
    "MI PUEBLO DELI & GROCERY": 600,
    # Washington Heights taqueria (1468 St Nicholas Avenue); tacos,
    # confirmed via restaurantguru/Uber Eats.
    "MI RANCHITO MEXICAN RESTAURANT": 457,
    # Food-hall stall inside Urbanspace Vanderbilt (230 Park Avenue); a
    # pork belly bao, confirmed via ezCater/zmenu.
    "MIAN KITCHEN": 599,
    # Midtown restaurant (24 West 55th Street); a kale Caesar salad,
    # confirmed on the restaurant's own site.
    "MICHAEL'S": 2200,
    # Lower East Side Mexican/Spanish restaurant (17 Orchard Street); an
    # elote placero, confirmed via stoop.bar's listing.
    "MICTLAN MEXICO": 900,
    # West Village restaurant (310 Bleecker Street); tomato basil
    # bruschetta, confirmed on the restaurant's own happy-hour menu.
    "MIGARBA": 800,
    # Little Italy/Nolita sushi spot (85 Kenmare Street); a Mikaku salad,
    # confirmed via the restaurant's own menu listing.
    "MIKAKU": 1250,
    # Washington Heights bagel shop (4003 Broadway); a plain bagel,
    # confirmed via the restaurant's online-ordering menu.
    "MIKE'S BAGELS": 140,
    # Shabu-shabu restaurant (Manhattan's only location of this chain,
    # which otherwise operates in Flushing and Temple City, CA); a lunch
    # special, confirmed on the restaurant's own menu.
    "MIKIYA WAGYU SHABU HOUSE": 2900,
    # Upper West Side cafe (694 Columbus Avenue); a Caesar salad,
    # confirmed via Yelp/allmenus listing.
    "MILA CAFE": 395,
    # Lower East Side bistro (81 Ludlow Street); an order of French
    # fries, confirmed via Yelp menu listing.
    "MILA'S BISTRO": 1000,
    # SoHo/Nolita brunch spot (160 Prince Street); buttermilk pancakes,
    # confirmed on the restaurant's own site.
    "MILADY'S": 1500,
    # Upper West Side pizzeria (1522 Amsterdam Avenue); penne ala vodka,
    # confirmed on the restaurant's own site; a different, unrelated
    # business from Milano's Bar and Milano's Pizzeria.
    "MILANO PIZZA AND PASTA": 1400,
    # East Village bakery (2030 3rd Avenue); a muffin, confirmed via
    # delivery-app listing.
    "MILENIO BAKERY": 125,
    # Chelsea bar (166 9th Avenue); cheddar cheese curds, confirmed via
    # menu listing.
    "MILK & HOPS": 400,
    # Chinatown wellness cafe (166 Mott Street); a protein ball,
    # confirmed via DoorDash menu.
    "MILKWEED STUDIO": 375,
    # Midtown East soft-serve shop (130 East 57th Street); a chocolate
    # vanilla twist with toppings, confirmed via The Infatuation review.
    "MILKY ICE": 600,
    # East Village ramen shop (536 East 5th Street); a bean sprout
    # salad, confirmed via Yelp menu listing.
    "MINCA RAMEN FACTORY": 450,
    # Chinatown restaurant (237 Grand Street); a lunch special,
    # confirmed via the restaurant's own listing.
    "MING KEE KITCHEN": 900,
    # Chinatown restaurant (61 Mott Street); wonton noodle soup,
    # confirmed via restaurantji/Yelp menu listing.
    "MING WONG": 1185,
    # East Village deli (230 East 14th Street); an empanada, confirmed
    # via an EV Grieve article.
    "MINI GOURMET DELI": 300,
    # West Village French brasserie (225 West 12th Street); French
    # onion soup, confirmed via the restaurant's own menu (using the
    # lower of two sourced figures).
    "MINO BRASSERIE": 1400,
    # Greenwich Village Indian restaurant (95 Macdougal Street); a
    # two-piece vegetable samosa, confirmed on the restaurant's own
    # site.
    "MINT MASALA": 799,
    # Lower East Side ice cream shop (302 Grand Street); a Hong
    # Kong-style egg waffle, confirmed via menu listing.
    "MINUS CELSIUS ICE CREAM": 425,
    # Murray Hill restaurant (120 East 34th Street); a green salad,
    # confirmed via menupages/Yelp listing.
    "MIRAJ HEALTHY GRILL": 695,
    # Washington Heights seafood restaurant (3640 Broadway); a ceviche,
    # confirmed via the restaurant's own online-ordering menu.
    "MIRE STAR": 1150,
    # West Village restaurant (259A Hudson Street); white rice,
    # confirmed via the restaurant's own menu PDF.
    "MISHIK": 500,
    # East Village Italian restaurant (36 East 4th Street); crispy
    # artichokes, confirmed on the restaurant's own site.
    "MISIRIZZI": 1200,
    # East Village sushi restaurant (328 East 6th Street); edamame,
    # confirmed on the restaurant's own site.
    "MISO SUSHI": 650,
    # West Village ramen restaurant (535 Hudson Street); pork gyoza,
    # confirmed via Caviar menu listing.
    "MISOYA": 1100,
    # Alphabet City Caribbean restaurant (109 Avenue A); rice and peas,
    # confirmed via menu listing; its former SoHo sister location has
    # since closed, leaving this its only active Manhattan spot.
    "MISS LILY'S 7A CAFE": 600,
    # Upper East Side bakery (400 East 82nd Street); a chocolate
    # croissant, confirmed via SinglePlatform menu.
    "MISS MADELEINE": 495,
    # Harlem soul food restaurant (366 West 110th Street); a side of
    # mashed potatoes, confirmed via allmenus listing.
    "MISS MAIME'S SPOONBREAD TOO": 800,
    # Flatiron Korean restaurant (41 West 24th Street); kimchi jjigae,
    # confirmed via DoorDash menu listing.
    "MISTA OH": 2199,
    # East Village bar/kitchen (105 1st Avenue); the Paradise Burger,
    # confirmed via the restaurant's own menu.
    "MISTER PARADISE": 1200,
    # Sushi counter inside the Lotte NY Palace hotel (455 Madison
    # Avenue); its seasonal tasting menu is the only menu tier offered,
    # confirmed via the restaurant's own site.
    "MITANI NEW YORK": 70000,
    # Midtown Thai restaurant (37 West 46th Street); pad Thai, pad
    # se-ew, and basil fried rice are all priced the same; confirmed via
    # the restaurant's own menu.
    "MITR THAI": 2000,
    # Lower East Side cafe, also DBA "Mxdin" (71 Orchard Street);
    # heirloom tomato toast, confirmed via the restaurant's own menu.
    "MIXED INGREDIENTS": 900,
    # Upper West Side sushi bar (642 Amsterdam Avenue); the dinner
    # bento, its most-ordered item, confirmed via menu listing.
    "MIYAKO": 2195,
    # Upper West Side hibachi/sushi restaurant (940 Amsterdam Avenue);
    # the lunch special (includes soup), confirmed via menu listing.
    # Distinct from the similarly-named "New Mizu Sushi" (350 East 9th
    # Street) and "Mizu Sushi & Ramen" (29 East 20th Street), which
    # DOHMH registers under different, longer names.
    "MIZU": 3000,
    # Midtown East Irish pub (9 East 45th Street); the Angus cheddar
    # burger, confirmed via the restaurant's own menu.
    "MJ SMITH FOOD & SPIRITS": 2000,
    # East Village banh mi shop (77 2nd Avenue); a banh mi, confirmed
    # via menu listing.
    "MOC MAC": 1200,
    # Upper West Side dessert shop (222 West 79th Street); the Korean
    # chicken burger (delivery price), confirmed via menu listing.
    # Distinct from the "Mochidoki" mochi-ice-cream chain (2 Manhattan
    # locations, skipped).
    "MOCHI DOLCI": 1500,
    # Chinatown bakery-cafe (105 East Broadway); a BBQ pork bao or a
    # coffee/milk tea, both priced the same, confirmed via menu listing.
    "MODERN COFFEE HOUSE": 150,
    # Garment District ramen shop (302 West 39th Street); tonkotsu,
    # chicken, miso, and vegetarian ramen are all priced the same,
    # confirmed via the restaurant's own menu.
    "MODERN TEA & SALAD": 1300,
    # Washington Heights Puerto Rican restaurant (3340 Broadway); pork
    # chunks or roasted pork mofongo, both priced the same, confirmed
    # via menu listing. "Pizza del Valle" is a secondary DBA at the same
    # address, not a separate location; a former Bronx offshoot has
    # since closed, leaving this its only active spot.
    "MOFONGO DEL VALLE / PIZZA DEL VALLE": 1750,
    # Lower East Side omakase restaurant (85 Stanton Street); its
    # 13-course omakase is the only menu offered, confirmed via the
    # restaurant's own site. Distinct from "Mojo Omakase" (Chelsea, now
    # closed), a separate DBA by the same founder.
    "MOJO EAST": 5500,
    # Publicly accessible hotel lounge on the 35th floor of the
    # Mandarin Oriental (80 Columbus Circle); the scallion rice pancake,
    # its cheapest food item, confirmed via menu listing. Walk-ins
    # accepted, no membership required, unlike the Erewhon/Mogador venue
    # skipped this same batch (see AI_LOG.md).
    "MO LOUNGE / THE BAR AT MANDARIN ORIENTAL / LOBBY LOUNGE": 1500,
    # East Village coffee house, also DBA "Moka Mo Coffee House" (90
    # West Houston Street); the classic egg & three cheeses breakfast
    # plate, confirmed via Toast ordering page.
    "MOKA MO": 1200,
    # Times Square cafe (687 8th Avenue); the buffalo chicken & cheddar
    # sandwich, its most-ordered item, confirmed via delivery listing.
    # A same-named chain exists in Brooklyn/Queens/NJ, but this is the
    # only active Manhattan location.
    "MOKAFE": 1200,
    # East Village omakase restaurant (138 2nd Avenue); its twelve-
    # course omakase is the cheapest set menu offered, confirmed via
    # the restaurant's own site.
    "MOKO": 4800,
    # East Village restaurant (109 Saint Marks Place); a small plate
    # (garden ceviche/sweet plantain/pop rocks, all priced the same),
    # confirmed via menu listing.
    "MOKYO": 1300,
    # Gramercy Irish pub operating since 1895 (287 3rd Avenue); a
    # traditional shepherd's pie, confirmed via the restaurant's own
    # site. Checked for shared ownership with the similarly-named
    # "Molly's Coffee House" and "Molly's Cupcakes" below -- no
    # connection found; three unrelated businesses.
    "MOLLY'S": 1900,
    # East Village coffee shop opened ~March 2026 (22 Saint Marks
    # Place; DOHMH's stored name has a mojibake apostrophe); a matcha
    # latte, confirmed via delivery listing.
    "MOLLY’S COFFEE HOUSE": 500,
    # West Village outpost of the Chicago-founded cupcake chain (228
    # Bleecker Street); a single cupcake, the standard order unit,
    # confirmed via delivery/menu listing. The chain has other
    # locations across several states, but this is its only NYC spot.
    "MOLLY'S CUPCAKES": 405,
    # Hell's Kitchen theater-district restaurant (402 West 43rd Street,
    # Livanos Restaurant Group); grilled chicken souvlaki, lunch menu,
    # confirmed via the restaurant's own site.
    "MOLYVOS": 2300,
    # Hell's Kitchen restaurant (701 9th Avenue); cinnamon French
    # toast, brunch menu, confirmed via menu listing. The same group
    # (Hell's Kitchen Hospitality) runs a second Mom's Kitchen & Bar in
    # Astoria, Queens -- outside Manhattan-only scope, not disqualifying.
    "MOM'S KITCHEN & BAR": 1800,
    # Nolita restaurant from the Thai Diner/Uncle Boons team (203 Mott
    # Street); the Finger Combo (3 chicken fingers + Mommy Cake + side +
    # drink), confirmed via Toast ordering page.
    "MOMMY PAI'S": 1900,
    # Harlem soul food counter (2546 7th Avenue); 6-piece Magic Wings,
    # confirmed via Toast ordering page. Distinct from unrelated
    # Tibetan/Himalayan "Momo Kitchen" businesses with a similar name.
    "MOMO'S MAGIC KITCHEN": 895,
    # Murray Hill ramen restaurant (342 Lexington Avenue), part of chef
    # Morimoto's multi-city Momosan chain; tonkotsu ramen, confirmed via
    # delivery listing. This is its only Manhattan location -- its
    # other locations are in Boston, San Jose, Waikiki, and Wynwood.
    "MOMOSAN RAMEN & SAKE": 2530,
    # Inwood cafe (231A Dyckman Street); a vegetarian flatbread, its
    # cheapest flatbread, confirmed via the restaurant's own site. A
    # second location exists in the Bronx, outside Manhattan-only scope.
    "MON AMOUR COFFEE & WINE": 1025,
    # Midtown rooftop lounge (960 6th Avenue, entrance at 71 West 35th
    # Street); Parmesan truffle fries, its cheapest small plate,
    # confirmed via the restaurant's own site.
    "MONARCH (71 W 35ST ENTRANCE)": 1900,
    # East Village coffee shop/creperie, also DBA "Moncheri Coffee Shop
    # & Creperie" (323 2nd Avenue); a Nutella crepe, confirmed via
    # menu listing.
    "MONCHERI": 800,
    # Gramercy basement sushi takeout spot (325 East 21st Street); the
    # 2-classic-roll lunch special with miso soup, confirmed via
    # delivery listing.
    "MONDO SUSHI": 1099,
    # Tribeca bar (57 Murray Street); a house Monks Pils/IPA during
    # weekday happy hour, confirmed via the bar's own site. The owners
    # run other, separately-named sister bars, none sharing this name.
    "MONK MCGINNS": 600,
    # Hell's Kitchen bar/kitchen (754 9th Avenue); a chicken bao,
    # confirmed via the restaurant's own menu.
    "MONKEY THIEF": 1600,
    # East Village restaurant, also styled "MONO+MONO" (116 East 4th
    # Street); the small MONO Chicken Combo (6pc wings + 4pc chicken
    # strips), confirmed via menu listing.
    "MONOMONO": 1500,
    # Upper East Side French bistro (853 Lexington Avenue); the MB
    # Burger, confirmed via the restaurant's own menu. Checked for
    # shared ownership with the East Village cocktail bar "Monsieur" --
    # confirmed genuinely unrelated (different owners/concepts).
    "MONSIEUR BISTRO": 2800,
    # Murray Hill deli since 2017 (645 2nd Avenue); the Two Egg & Meat
    # Sandwich, confirmed via menu listing.
    "MONTAGU'S GUSTO": 736,
    # Upper East Side diner (2162 2nd Avenue); 2 eggs your way with
    # home fries and toast, confirmed via menu listing.
    "MONTE CARLO DINER": 1095,
    # Greenwich Village Italian restaurant (97 MacDougal Street); its
    # 3-course tasting menu, confirmed as the lowest concrete price
    # point via the restaurant's own site.
    "MONTE'S TRATTORIA": 4500,
    # West Village sushi restaurant, the sole NYC outpost of Chicago's
    # Michelin-starred Moody Tongue Brewery (150 West 10th Street); a
    # two-maki-roll selection, confirmed via the restaurant's own menu.
    "MOODY TONGUE SUSHI": 2400,
    # West Village Thai restaurant from the Pata Cafe family, opened
    # 2025 (117 West 10th Street); the Moo Puang marinated pork dish,
    # confirmed via menu listing.
    "MOON & BACK": 1600,
    # Upper West Side Cantonese restaurant (2642 Broadway); the Hong
    # Kong style lo mein combo, confirmed via menu listing.
    "MOON KEE": 2232,
    # Nolita location of a vegan-burger mini-chain otherwise based in
    # Brooklyn and the Hudson Valley (72 Kenmare Street); the MB
    # Classic Cheeseburger, confirmed via menu listing. This is its
    # only Manhattan location.
    "MOONBURGER": 1373,
    # Koreatown restaurant from chef Hoyoung Kim (29 East 32nd Street);
    # spicy fried chicken wings, confirmed via menu listing. Distinct
    # from the chef's other, separately-named restaurant Jua.
    "MOONO": 2200,
    # West Village location of an upstate-NY-rooted bagel brand (58
    # West 8th Street); the pizza stuffed bagel, confirmed via menu
    # listing. This is its only Manhattan location -- its other
    # location is in Woodstock, NY.
    "MOONRISE BAGELS": 900,
    # Upper East Side location of a multi-city paletas chain, trading
    # as "Morelia Gourmet Paletas" (1435 1st Avenue); a standard-flavor
    # paleta, confirmed via menu listing. This is its only Manhattan
    # location.
    "MORELIA": 749,
    # Lower East Side ice cream shop (215 Bowery); an ice cream
    # sandwich, confirmed via delivery listing. The brand's own
    # locations page lists only this one active store.
    "MORGENSTERN'S FINEST ICE CREAM": 1000,
    # SoHo sushi-omakase counter from Catch/Shuko alumni (144 Sullivan
    # Street); its 16-course omakase tasting menu is the only price
    # point offered (no a la carte or lunch option), confirmed via
    # Resy. Confirmed distinct from "Mori Coffee" below (different
    # address, cuisine, and ownership).
    "MORI": 12500,
    # Murray Hill/Kips Bay cafe (529 2nd Avenue); a strawberry matcha
    # latte, confirmed via delivery listing. Confirmed distinct from
    # the SoHo sushi restaurant "Mori" above.
    "MORI COFFEE": 550,
    # Upper East Side diner (949 2nd Avenue); a regular cheeseburger,
    # confirmed via menu listing.
    "MORNING STAR CAFE": 1095,
    # Morningside Heights park kiosk (353 West 110th Street, run by
    # "Crabman Mike"); the shrimp boil for one lunch special,
    # confirmed via the operator's own site. DOHMH also separately
    # registers "MORNINGSIDE PARK CAFE" at this exact same address --
    # same business, same operator, skipped as a duplicate
    # registration rather than priced twice.
    "MORNINGSIDE CAFE": 1000,
    # West Village cafe, branded "Moshava Coffee" (47 West 8th Street);
    # a plain croissant, its cheapest food item, confirmed via the
    # cafe's own menu.
    "MOSHAVA": 425,
    # Nolita bar, independently owned (18 Spring Street); spicy fried
    # chickpeas, its cheapest food item, confirmed via menu breakdown.
    "MOTHER'S RUIN": 500,
    # 24-hour Chinatown/Lower East Side sandwich counter (58 Kenmare
    # Street); a spicy chicken or fish sandwich, its cheapest sandwich,
    # confirmed via delivery listing.
    "MOTT CORNER": 1080,
    # Midtown restaurant (33 West 54th Street); arancini, happy hour,
    # confirmed via the restaurant's own menu.
    "MOZZARELLA & VINO": 800,
    # Hell's Kitchen bar and grill (596 10th Avenue); mozzarella
    # sticks, its cheapest appetizer, confirmed via menu listing.
    "MR. BIGGS BAR AND GRILL": 800,
    # West Village Italian restaurant (33 West 8th Street); polipetti
    # alla luciana, confirmed via menu summary.
    "MR. CAPRI": 1600,
    # Chinatown/Two Bridges restaurant (40 Market Street); pork buns,
    # confirmed via menu aggregator. Distinct from unrelated "Mr.
    # Fong" BBQ/noodle restaurants in California.
    "MR. FONG'S": 700,
    # Midtown restaurant (135 West 50th Street); egg fried rice, its
    # cheapest item, confirmed via delivery listing. A generic-sounding
    # name with no evidence of being part of a specific chain.
    "MR. FRIED RICE": 1100,
    # Times Square dollar-slice counter (1656 Broadway); two slices,
    # the realistic "meal" at a counter that sells by the slice,
    # same convention as this file's other dollar-pizza entries.
    "MR. PIZZA": 300,
    # Rooftop restaurant/bar atop Hotel Indigo LES (180 Orchard Street);
    # a burger, confirmed via TheFork menu listing. Confirmed single
    # location -- no second Mr. Purple found anywhere.
    "MR. PURPLE": 1900,
    # Lower East Side ramen shop (170 Allen Street); Tonkotsu Ramen,
    # confirmed directly on the restaurant's own current menu. Its own
    # site lists only this one address.
    "MR. TAKA RAMEN": 1900,
    # East Village/Gramercy salad and juice bar (328 East 14th Street);
    # a build-your-own bowl, confirmed via delivery listing. Confirmed
    # single location.
    "MRS. GREEN SALAD & JUICE": 1095,
    # SoHo crepe counter (447 Broadway); a crispy chicken fillet crepe,
    # confirmed via delivery listing. Confirmed single location.
    "MS. WU SAVORY CREPES": 1495,
    # Lower East Side Korean restaurant from chef Esther Choi (163 Allen
    # Street); pork belly buns, confirmed via menu listing. Choi operates
    # other restaurants under different names (mokbar, GAHM) but "Ms.
    # Yoo" itself has only this one location.
    "MS. YOO": 1400,
    # East Village sit-down restaurant (307 East 9th Street); French
    # breakfast, confirmed via menu aggregator listing. Part of the
    # broader "Mud" brand family (Mudtruck cart, a Mudpark kiosk) but no
    # second DOHMH registration under the exact name "Mudspot" exists.
    "MUDSPOT": 795,
    # TriBeCa diner, operating since 1977 (126 Chambers Street); fried
    # mozzarella, confirmed via menu-with-price listing. Confirmed
    # single location.
    "MUDVILLE9": 999,
    # Koreatown restaurant and bar (10 West 32nd Street); a kimchi
    # fried rice set, confirmed via delivery listing. Confirmed single
    # location.
    "MUI KITCHEN & BAR": 1800,
    # Chef Jungsik Yim's 2026 tasting-room concept (151 West 30th
    # Street), distinct from his flagship "Jungsik" restaurant; its
    # 8-course tasting menu is the only price point offered, confirmed
    # via Resy/press coverage. Confirmed single location.
    "MUJE": 15000,
    # Murray Hill pub, DOHMH name "Mulligan's" (commonly "Mulligan's
    # Pub"), same address confirming same business (267 Madison
    # Avenue); a turkey club, confirmed via menu aggregator. Confirmed
    # single location.
    "MULLIGAN'S": 1150,
    # Hamilton Heights/Washington Heights Indian restaurant (1768
    # Amsterdam Avenue); chicken tikka masala, confirmed via delivery
    # listing. Confirmed single location.
    "MUMBAI MASALA": 1500,
    # Midtown East restaurant (152 East 46th Street); a $17 lunch
    # special, confirmed via delivery listing. A sister restaurant
    # ("Sathi") exists under a different name by the same ownership
    # group -- not disqualifying, same pattern as prior batches.
    "MUNA": 1700,
    # Washington Heights crepe counter, storefront branded "Los
    # Munchies Crepes" at the same DOHMH-registered address (601 West
    # 180th Street); a build-your-own crepe, confirmed via Toast
    # ordering listing. Confirmed single location.
    "MUNCHIES CREPES": 800,
    # Restaurant inside the Warwick New York Hotel (65 West 54th
    # Street); a papaya salad, confirmed via menu aggregator. Confirmed
    # single location.
    "MURALS ON 54, RANDOLPH'S": 1500,
    # Midtown East pub, operating since 1976/77 (986 2nd Avenue);
    # mozzarella sticks, confirmed directly on the restaurant's own
    # current menu. Confirmed single location.
    "MURPHY'S IRISH PUB": 1442,
    # Upper East Side bar (417 East 70th Street); a beef patty,
    # confirmed via menu aggregator. A same-named Bridgeport, CT
    # location was found but is already closed; confirmed single
    # active location.
    "MURPHY'S LAW": 600,
    # Murray Hill Filipino restaurant (165 Lexington Avenue); beef tapa
    # silog, confirmed via delivery listing. Confirmed single location.
    "MURRAY CAFE": 2064,
    # Murray Hill diner, operating since 2005 (222 Lexington Avenue);
    # two eggs any style, confirmed via menu aggregator. Confirmed
    # single location.
    "MURRAY HILL DINER": 1195,
    # Chelsea/Flatiron bagel shop (500 Avenue of the Americas); a plain
    # bagel with cream cheese, confirmed directly on the restaurant's
    # own current menu for this exact location.
    "MURRAY'S BAGELS": 525,
    # Tribeca Indian restaurant (133 Duane Street); a dal, confirmed
    # via menu listing. This is a genuine Houston-based brand's
    # Manhattan "second outpost," but only one Manhattan DOHMH row
    # exists -- same edge case as Roberta's and Dinosaur Bar-B-Que
    # (multi-city chains with a single Manhattan registration).
    "MUSAAFER": 2300,
    # Harlem wine bar (420 Lenox Avenue, also addressed as 420 Malcolm
    # X Boulevard); a BLT sandwich, confirmed directly on the
    # restaurant's own current menu. Confirmed single location.
    "MUSETTE WINE BAR": 800,
    # Chelsea bar and restaurant (352 7th Avenue); fish and chips,
    # confirmed via menu-rate listing. A different-named sister bar
    # ("Mustang Sally's") from the same owners isn't disqualifying.
    "MUSTANG HARRY'S": 2000,
    # Murray Hill/East Side dollar-slice pizzeria (690 Lexington
    # Avenue); two Margherita slices, the realistic "meal" at a
    # counter that sells by the slice, same convention as this file's
    # other dollar-pizza entries. An unrelated, already-closed "My
    # Pie" once existed on the Upper West Side -- confirmed no other
    # current locations.
    "MY PIE": 1390,
    # Upper East Side Greek restaurant (25 East 83rd Street);
    # tzatziki, its cheapest confirmed item, consistent with this
    # file's upscale-restaurant convention. Confirmed single location.
    "MYKONIAN HOUSE": 1100,
    # Washington Heights dollar-slice pizzeria, storefront branded
    # "N&M's Pizza Bar" at the same address (2048 Amsterdam Avenue);
    # two cheese slices, the realistic "meal," same convention as this
    # file's other dollar-pizza entries. Confirmed single location.
    "N & M PIZZA": 700,
    # Nolita location of an Austin-based burger chain (25 Cleveland
    # Place); "The Single," confirmed via delivery listing. A genuine
    # multi-city chain, but Austin/Chicago/Denver/Nashville/Vegas are
    # all outside Manhattan/NYC, so this is its only Manhattan DOHMH
    # row -- same edge case as Musaafer above.
    "NADC BURGER": 900,
    # Upper West Side Chinese restaurant (2817 Broadway); a one-person
    # sauerkraut fish order, confirmed via delivery listing. A second
    # Manhattan location (654 9th Avenue) was found but confirmed
    # closed per Yelp; other active locations are in Queens/Brooklyn,
    # outside Manhattan. Confirmed single active Manhattan location.
    "NAI BROTHER SAUERKRAUT FISH": 1495,
    # East Village Filipino restaurant from the "Unapologetic Foods"
    # group (201 1st Avenue, opened Dec 2023); lumpiang hubad, its
    # cheapest confirmed item, confirmed via delivery listing. Sister
    # restaurants under different names (Dhamaka, Semma) aren't
    # disqualifying -- same pattern as prior batches. Confirmed single
    # location under this name.
    "NAKS": 1700,
    # TriBeCa bagel and ice cream shop (108 Chambers Street); a plain
    # cream cheese bagel, confirmed via delivery listing. Confirmed
    # single location.
    "NALAS BAGEL AND ICE CREAM": 550,
    # Chinatown/Lower East Side Vietnamese restaurant (245 Grand
    # Street); pho bo vien, its cheapest pho bowl, confirmed via
    # delivery listing. Confirmed single location.
    "NAM SON": 1725,
    # Flatiron Thai restaurant, operating since 2010 (31 East 21st
    # Street); pad thai, confirmed via delivery listing. Confirmed
    # single, non-chain location.
    "NANA THAI STREET": 1700,
    # NoMad location of a large Japanese matcha-cafe chain (1250
    # Broadway); a matcha cheesecake, its representative food item at
    # this dessert-and-drinks cafe, confirmed via delivery listing. A
    # genuine ~80-location Japan-based chain plus a Las Vegas spot,
    # but this is its only Manhattan/NYC-area location -- same edge
    # case as NADC Burger above.
    "NANA'S GREEN TEA": 1080,
    # Garment District Korean BBQ restaurant (793 6th Avenue); a
    # handmade fried dumpling, confirmed via menu aggregator listing.
    # One secondhand source flagged it as "out of business" against
    # DOHMH's active status and other current listings; trusting
    # DOHMH as the status source of truth, same as the Ippudo NY
    # precedent (batch 63). Confirmed single location.
    "NANGMAN BBQ": 800,
    # Inwood Peruvian restaurant (4927 Broadway); a quarter roasted
    # chicken lunch special, confirmed directly on the restaurant's
    # own current menu. Confirmed single location.
    "NAPA IN THE HEIGHTS": 1095,
    # Flatiron Turkish restaurant (34 East 20th Street); a kebab,
    # confirmed via delivery listing. A differently-branded "Nar
    # Turkish Halal" (Madison, WI) and an unrelated "Nar Restaurant"
    # (Mountain View, CA) exist, but no shared-ownership evidence and
    # no second Manhattan location found.
    "NAR": 3099,
    # Financial District sushi restaurant (76 Pearl Street); a
    # 2-roll lunch special with soup or salad, confirmed via Toast
    # ordering listing. Confirmed single location (checked
    # specifically for other "Nara Sushi" locations).
    "NARA": 1400,
    # Midtown West restaurant (43 West 54th Street); a salad, its
    # cheapest confirmed item (entrees run $30-75), consistent with
    # this file's upscale-restaurant convention. Confirmed single
    # location.
    "NARI": 1800,
    # Union Square upscale Thai restaurant (5 East 17th Street); a
    # chicken herb soup, its cheapest confirmed item (other entrees
    # run $36-75), consistent with this file's upscale-restaurant
    # convention. Confirmed single location.
    "NARKARA": 3500,
    # Rockefeller Center restaurant; a 2-course prix fixe, confirmed
    # via Rockefeller Center's own event page. DOHMH lists "10 West
    # 50th Street" while the restaurant is publicly known by its
    # "610 5th Avenue" Rockefeller Center concourse entrance -- same
    # block-spanning complex (confirmed via other DOHMH rows at both
    # "West 50th Street" and "5 Avenue" addresses in this immediate
    # area), not a genuine address mismatch like the Ms. Kim's case
    # in batch 82. Confirmed single location.
    "NARO": 4000,
    # West Village pastry shop (11 Waverly Place), the brand's
    # first-ever location (opened Jan 2026); two pastries, the
    # standard order, confirmed via the restaurant's own site.
    # Confirmed single location.
    "NATA": 800,
    # Washington Heights noodle shop (2129 Amsterdam Avenue),
    # originally a Queens Night Market stall and now has one
    # permanent brick-and-mortar home; Singapore noodles, confirmed
    # via delivery listing. Confirmed single location.
    "NATIVE NOODLES": 1300,
    # Chinatown Chinese restaurant (42 Bowery); roast pork with
    # noodle soup, confirmed via menu aggregator listing. An
    # unrelated, differently-named "Wing Wong Chinese Restaurant"
    # also exists as a separate listing -- not disqualifying.
    # Confirmed single location.
    "NB WING WONG": 750,
    # Upper East Side diner (1090 Madison Avenue); two eggs any
    # style, confirmed via Toast ordering listing. Confirmed single
    # location.
    "NECTAR": 1400,
    # SoHo coffee shop (107 Thompson Street); avocado toast, its most
    # substantial confirmed food item at this mostly coffee-and-
    # drinks spot, confirmed via menu aggregator listing. Confirmed
    # single location.
    "NEIBERHUD": 1200,
    # Washington Heights fried-chicken spot (2236 Amsterdam Avenue);
    # a 4-piece fried chicken box, confirmed via delivery listing.
    # Confirmed single location.
    "NELLY'S CHICKEN & PIZZA": 1200,
    # Flatiron/NoMad private members' coworking club ("NeueHouse
    # Madison Square," 110 East 25th Street); one summer roll,
    # confirmed via Toast ordering listing. A real multi-city club
    # chain (also LA/Hollywood, Venice), but this is its only
    # Manhattan location -- same edge case as Musaafer/NADC Burger/
    # Nana's Green Tea above.
    "NEUEHOUSE": 800,
    # Lower East Side/Chinatown snack counter, also known as "New Ah
    # Ping Snacketeria" (45 Division Street); a fish ball soup
    # (~10 fish balls), the only exactly-priced item found, confirmed
    # via press/menu summary. Confirmed single location.
    "NEW ARPING": 300,
    # Upper West Side Chinese restaurant (666 Amsterdam Avenue); a
    # dinner combo special (entree + rice + egg roll or soda),
    # confirmed via menu aggregator listing. Confirmed single
    # location -- its own ordering site is specific to this address.
    "NEW ASIA": 1295,
    # Washington Heights/Inwood pizzeria and coffee shop (4312
    # Broadway); a breakfast egg platter (2 eggs, meat, potato,
    # toast), confirmed via delivery listing. An unrelated "Broadway
    # Pizza" chain exists under a different name/ownership, not
    # disqualifying. Confirmed single location.
    "NEW BROADWAY PIZZERIA AND COFFEE": 900,
    # Chinatown bakery (242 Canal Street); two roast pork buns, the
    # standard 2-item order, same convention as this file's other
    # bakery/pastry-counter entries, confirmed via press/menu summary.
    # Confirmed single location.
    "NEW CAMERON BAKERY": 450,
    # Gramercy/Kips Bay Chinese restaurant (285 3rd Avenue); roast
    # pork fried rice, confirmed via delivery listing. A differently-
    # named "New China III" exists in Queens, not disqualifying.
    # Confirmed single Manhattan location.
    "NEW CHINA": 1795,
    # Upper East Side Chinese restaurant (1650 3rd Avenue); a lunch
    # special (fried rice/lo mein/sesame chicken), confirmed via
    # delivery listing. Confirmed single location -- has its own
    # dedicated reservation page specific to this address.
    "NEW CHINATOWN": 1400,
    # Upper West Side Chinese restaurant (2199 Broadway); sesame
    # chicken, confirmed via menu listing. Confirmed single location
    # -- has its own dedicated site for this address.
    "NEW COTTAGE": 1595,
    # East Village Chinese restaurant (2413A 2nd Avenue); General
    # Tso's chicken, confirmed via delivery listing. Confirmed single
    # location.
    "NEW DRAGON": 1250,
    # Chelsea Chinese restaurant (393 8th Avenue); a dinner daily
    # special (eggplant with pork, fried rice, egg roll), confirmed
    # via press menu summary. Confirmed single location.
    "NEW DYNASTY": 1125,
    # East Side Chinese restaurant, also known simply as "Fresh Wok"
    # (1777 1st Avenue); chicken with broccoli, confirmed via menu
    # aggregator listing. Confirmed single location.
    "NEW FRESH WOK": 960,
    # Harlem Chinese restaurant (398A West 145th Street); a General
    # Tso's chicken combo with rice/soup, confirmed via menu
    # aggregator listing. Confirmed single location.
    "NEW GOLDEN DRAGON": 1795,
    # Washington Heights Chinese restaurant (757 Saint Nicholas
    # Avenue); a boneless spare ribs special combo platter, confirmed
    # via online-ordering listing. Confirmed single location.
    "NEW GOLDEN EMPIRE": 1275,
    # Inwood Chinese restaurant (4247 Broadway); a chicken chow mein
    # combo platter, confirmed via menu aggregator listing. Confirmed
    # single location.
    "NEW GOLDEN STAR RESTAURANT": 1375,
    # Hell's Kitchen Chinese restaurant (760 10th Avenue); chicken lo
    # mein or chow mein, confirmed via menu aggregator listing.
    # Confirmed single location.
    "NEW HAPPY JOY CHINESE KITCHEN": 1000,
    # Chinatown seafood restaurant (11 Division Street); a lunch
    # special (entree + rice + soup), confirmed via the restaurant's
    # own dedicated site. Confirmed single location.
    "NEW HUA XIA SEAFOOD RESTAURANT": 1000,
    # East Harlem Ivorian/West African restaurant (76 East 119th
    # Street); spaghetti with beef, confirmed via delivery listing.
    # Confirmed single location.
    "NEW IVOIRE": 1400,
    # Lower East Side/Chinatown restaurant (83 Chrystie Street); a
    # three-meat combo over rice, confirmed via press/menu summary.
    # Confirmed single location.
    "NEW KIM TUONG": 1050,
    # Harlem Chinese restaurant (2025 7th Avenue / 2025 Adam Clayton
    # Powell Jr Blvd); a lunch special (chicken w. broccoli, with rice
    # + soup), confirmed via press/menu summary. DOHMH also
    # separately registers "NEW KING WOK" at this exact same address
    # and phone number (recently re-registered as "New King Wok Ying
    # Inc.") -- same business, same duplicate-registration pattern as
    # Morningside Cafe/Morningside Park Cafe (batch 81); priced once
    # here, "New King Wok" skipped as the duplicate.
    "NEW KING WOK RESTAURANT": 825,
    # East Village juice bar (2244 1st Avenue); the "Phat Blaster"
    # fresh juice, confirmed via UberEats/Yelp listings. Confirmed
    # single location.
    "NEW LEVEL JUICE": 800,
    # Upper West Side Chinese restaurant (1954 Amsterdam Avenue); a
    # small chicken lo mein, confirmed via menu-aggregator listing.
    # Confirmed single location.
    "NEW LUCK GARDEN": 450,
    # Chelsea/NoMad sushi restaurant (154 West 29th Street); miso
    # soup, confirmed via DoorDash listing. Confirmed single
    # location.
    "NEW M & J SUSHI BAR": 425,
    # East Village sushi restaurant (350 East 9th Street); an avocado
    # roll, confirmed via DoorDash/UberEats listings. Explicitly
    # checked against an unrelated Williamsburg, Brooklyn "Mizu
    # Sushi" -- different business, not disqualifying. Confirmed
    # single Manhattan location.
    "NEW MIZU SUSHI": 595,
    # East Village Chinese restaurant (547 2nd Avenue); Singapore Mei
    # Fun, confirmed directly on the restaurant's own site
    # (newmoonnyc.com). Confirmed single location.
    "NEW MOON": 1895,
    # Harlem Chinese restaurant (393 Lenox Avenue), DOHMH's registered
    # name; trades publicly as "Ocean Restaurant." A pork dumpling,
    # confirmed via menu-aggregator listing. Confirmed single
    # location.
    "NEW OCEAN": 975,
    # Lower East Side/Chinatown restaurant (39 East Broadway); Chaozhou
    # Fun Gor (shrimp dumplings), confirmed directly on the
    # restaurant's own site (sengseafood.com). Confirmed single
    # location.
    "NEW SENG SEAFOOD RESTAURANT": 650,
    # Chinatown restaurant (45 Catherine Street); an egg roll,
    # confirmed via Allmenus listing. Confirmed single location.
    "NEW SHUN WEI": 300,
    # Lower East Side Chinese restaurant (81 Allen Street); peanut
    # noodles, confirmed via secondary menu-aggregator listings.
    # Confirmed single location.
    "NEW SPRING BOY CHINESE RESTAURANT": 350,
    # East Village sushi restaurant (1694 2nd Avenue); a 3-roll order,
    # confirmed via DoorDash/UberEats listings. Confirmed single
    # location.
    "NEW SUKI ICHIRO": 1675,
    # Chinatown/Lower East Side restaurant (26 Eldridge Street); hot
    # sesame noodles, confirmed via Yelp. Confirmed single location.
    "NEW SUPER TASTE": 950,
    # Upper East Side Chinese restaurant (1328 3rd Avenue); an egg
    # roll, confirmed via Beyondmenu listing. Explicitly checked
    # against "New Tang's Restaurant" below for shared ownership --
    # confirmed unrelated (that business trades as "Tang Zi Zhong,"
    # no shared-ownership evidence found). Confirmed single location.
    "NEW TANG'S GARDEN": 340,
    # Washington Heights restaurant (306 Saint Nicholas Avenue), which
    # trades as "Tang Zi Zhong"; a lunch special, confirmed via
    # Restaurantguru listing. Confirmed unrelated to New Tang's Garden
    # above (see that entry). Confirmed single location.
    "NEW TANG'S RESTAURANT": 825,
    # Times Square pizzeria (236 West 40th Street); a cheese slice,
    # confirmed via menu-world.com listing. Confirmed single
    # location.
    "NEW TIMES SQUARE PIZZA": 150,
    # Midtown West Thai restaurant (127 West 56th Street), DOHMH's
    # registered name; trades publicly as "Topaz Thai Authentic."
    # Spring rolls, confirmed via Toast ordering listing. Confirmed
    # single location.
    "NEW TOPAZ": 995,
    # Upper East Side bagel shop (587 1st Avenue); a bagel with cream
    # cheese, confirmed via DoorDash listing. Explicitly checked for
    # a "New York Bagels & Cafe" chain -- none found. Confirmed single
    # location.
    "NEW YORK BAGELS & CAFE": 475,
    # Midtown East deli (369 Madison Avenue), DOHMH's registered name;
    # the same address now trades as "NY Deli Pizza & Cafe." A plain
    # bagel, confirmed via Slicelife listing. Confirmed single
    # location.
    "NEW YORK DELI & CAFE": 200,
    # Midtown East luncheonette (135 East 50th Street); the "Famous
    # Reuben Sandwich," confirmed via PriceListo. Explicitly checked
    # for a chain -- confirmed single location.
    "NEW YORK LUNCHEONETTE": 1325,
    # Chelsea pizzeria (413 8th Avenue); a cheese slice, confirmed via
    # a cheap-food price-tracking site. Explicitly checked for a
    # chain -- confirmed single location (same family since 1964, no
    # second Manhattan location).
    "NEW YORK PIZZA SUPREMA": 450,
    # Hell's Kitchen pizzeria (696 10th Avenue); garlic knots (4
    # pieces), confirmed via menu-aggregator listing. Confirmed
    # single location.
    "NEW YORK SAL'S PIZZERIA": 350,
    # Nolita restaurant (109 Mulberry Street), DOHMH's registered
    # name; trades publicly as "Vybes 109." Pea shoots dumplings (4),
    # confirmed via Toast ordering listing. Explicitly checked --
    # confirmed single location.
    "NEW YORK VYBES": 850,
    # Union Square newsstand/cafe (107 University Place); a coffee
    # (La Colombe), confirmed directly on the business's own site
    # (newsbarny.com). Confirmed genuine public walk-in cafe, single
    # location.
    "NEWSBAR CAFE": 350,
    # Midtown East Irish pub (218 East 52nd Street); soup of the day,
    # confirmed via Toast ordering listing. Explicitly checked --
    # confirmed single-location pub.
    "NIALL'S ON 52ND": 995,
    # Upper West Side pizzeria (2127 Amsterdam Avenue); a small
    # (10-inch) cheese pie, confirmed via DoorDash listing. Explicitly
    # checked -- confirmed single location.
    "NICCOLO PIZZERIA": 1295,
    # Penn Station-area steakhouse (9 Penn Plaza); a chopped salad,
    # confirmed via OpenTable. Confirmed single NYC location.
    "NICK & STEF'S STEAKHOUSE": 1800,
    # East Village pizzeria (1814 2nd Avenue), DOHMH's registered
    # name; trades publicly as "Nick's Restaurant & Pizzeria."
    # Meatballs, confirmed via ezCater/Slice listings. Explicitly
    # checked for a "Nick's Pizza" mini-chain -- none found. Confirmed
    # single location.
    "NICK'S PIZZA": 1500,
    # Upper East Side Italian restaurant (146 East 84th Street); Pollo
    # Scarpara, its cheapest confirmed item, consistent with this
    # file's upscale-restaurant convention. Confirmed via
    # Tripadvisor. Confirmed single location.
    "NICOLA'S": 2500,
    # East Village restaurant (1496 2nd Avenue); "Salmon By Nightly's,"
    # confirmed via The Infatuation/Yelp. Confirmed single location.
    "NIGHTLY'S": 1500,
    # Upper West Side restaurant (1280 Amsterdam Avenue), DOHMH's
    # registered name; trades publicly as "Nikko Hibachi Asian
    # Fusion." Japanese fried rice, confirmed via menu-aggregator
    # listing. Confirmed to be part of the multi-location "Nikko
    # Hibachi & Sushi" brand (also Queens, Hillcrest, Fairfield CT),
    # but this is its only Manhattan location -- same edge case as
    # Musaafer/NADC Burger/Nana's Green Tea/NeueHouse above.
    "NIKKO": 1400,
    # Upper West Side coffee shop (1090 Amsterdam Avenue); a bagel
    # with cream cheese, confirmed via a point-of-sale ordering site.
    # Confirmed single location.
    "NIKO COFFEE + MORE": 475,
    # Koreatown restaurant (21 West 35th Street); wagyu fried rice,
    # confirmed via DoorDash listing. Confirmed part of the real
    # LA+NYC "Chubby Group" chain, but this is its only Manhattan
    # location -- same edge case as Nikko above.
    "NIKU X": 999,
    # Upper West Side Mexican restaurant (522 Columbus Avenue); a
    # tostada, confirmed via Yelp. Confirmed single location.
    "NINA'S GREAT BURRITO BAR": 1400,
    # Flatiron hotel-lobby cafe (7 East 27th Street); an orange juice,
    # confirmed via DoorDash listing. Confirmed genuine public
    # walk-in cafe, single location.
    "NINEPIN CAFE": 500,
    # Roosevelt Island restaurant (549 Main Street), DOHMH's registered
    # name; trades publicly as "Nisi Bistro"/"Nisi Kitchen." The Golden
    # Morning Plate, confirmed via menu-aggregator listings. Confirmed
    # single location.
    "NISI": 1100,
    # Hell's Kitchen Italian restaurant (523 9th Avenue); an olive
    # tapenade bruschetta, confirmed via menu-world.com listing.
    # Confirmed single location.
    "NITTIS": 1100,
    # Lower East Side dumpling counter (394 Broome Street); pork and
    # shrimp shumai, confirmed directly on the restaurant's own site.
    # Explicitly checked for Flushing/Brooklyn locations -- none
    # found. Confirmed single location.
    "NIUKEE SHUMAI": 995,
    # Hell's Kitchen/Hudson Yards restaurant (485 10th Avenue); street
    # corn esquites, confirmed via menu aggregator. The business has
    # since rebranded in-place to "Talavera" (same physical
    # restaurant, not a second location). Confirmed single location.
    "NIZUC": 1400,
    # East Village sandwich shop (131 Avenue A); "The Famous NoFork,"
    # confirmed via Yelp/DoorDash menu. Confirmed a real 2-location
    # business (also 612 Crescent Ave, Bronx), but only one Manhattan
    # location -- same edge case as Musaafer/NADC Burger/Nikko above.
    "NO FORK": 1099,
    # NoHo juice bar and deli (208 Mercer Street); a falafel pita,
    # confirmed via DoorDash listing. Confirmed single location.
    "NO HO JUICE BAR & DELI": 500,
    # East Village cafe (280 East 10th Street); an Americano,
    # confirmed via menu listing. Confirmed single location.
    "NO NAZAR CAFE": 444,
    # Financial District coffee shop (12 John Street); an espresso,
    # confirmed via res-menu.net listing. Confirmed single location.
    "NO PLATES COFFEE": 400,
    # Lower East Side juice bar (193 Orchard Street); a small orange
    # juice, confirmed directly on the business's own site
    # (nopulp.com). Explicitly checked -- confirmed single location.
    "NO PULP": 799,
    # Washington Heights/Inwood restaurant (4480 Broadway), DOHMH's
    # registered name; trades as "No.1 Tex-Mex Express." A chicken
    # fried rice, confirmed via allmenus.com listing. Generic "No. 1"
    # naming is a common NYC takeout convention (same category as
    # this file's dollar-slice-shop and generic-"New ___" clusters),
    # not itself a chain signal. Confirmed single location.
    "NO. 1 RESTAURANT": 750,
    # Washington Heights seafood counter (1609 Saint Nicholas Avenue);
    # a lobster patty, confirmed via SinglePlatform listing. Confirmed
    # single location.
    "NO.1 CALLE 191 PESCADERIA": 300,
    # East Village restaurant (265 1st Avenue), DOHMH's registered
    # name; trades as "No.1 New York Kitchen." Pork dumplings (8
    # pieces), confirmed via Postmates listing. Same generic-naming
    # note as "No. 1 Restaurant" above. Confirmed single location.
    "NO.1 KITCHEN": 950,
    # Murray Hill/NoMad cafe (34 East 32nd Street); an espresso,
    # confirmed via Yelp menu. DOHMH also separately registers "NOA"
    # at this exact same address -- same single-business
    # duplicate-registration pattern as Morningside Cafe/Morningside
    # Park Cafe and New King Wok/New King Wok Restaurant (earlier
    # batches); priced once here, "NOA" skipped as the duplicate.
    "NOA, A CAFE": 400,
    # Kips Bay sushi restaurant (437 3rd Avenue); a tuna roll,
    # confirmed via allmenus listing. Confirmed single location.
    "NOBI SUSHI": 850,
    # Midtown West Italian restaurant near Carnegie Hall (257 West
    # 55th Street); soup of the day, confirmed via Yelp menu.
    # Confirmed single location.
    "NOCELLO": 800,
    # Upper West Side Mexican restaurant (842 Amsterdam Avenue); huevos
    # revueltos en salsa verde, confirmed via menupages listing.
    # Checked for a distinct active "Noche Mexicana" (without "II")
    # sibling row -- none found. Confirmed single location.
    "NOCHE MEXICANA II": 900,
    # Flatiron Michelin-starred sushi counter (37 West 20th Street); a
    # 20-course omakase, its only menu tier, confirmed via
    # Michelin/press coverage, consistent with this file's
    # upscale-restaurant/single-tasting-menu convention. Confirmed
    # single location.
    "NODA": 31500,
    # Koreatown gastropub (35 West 36th Street); fried pork dumplings
    # (3 pieces), confirmed via UberEats listing. Confirmed single
    # location.
    "NOGARI": 600,
    # Upper East Side gluten-free bakery/cafe (21 East 90th Street); a
    # muffin, confirmed via menu-aggregator listing. Checked for a
    # second active NYC location -- none currently confirmed.
    # Confirmed single location.
    "NOGLU": 700,
    # Koreatown Michelin-starred tasting-menu counter (49 West 32nd
    # Street); a 10-course tasting menu, its only tier, confirmed via
    # Michelin coverage, same upscale/single-tier convention as Noda
    # above. Confirmed single location.
    "NOKSU": 22500,
    # Nolita pizzeria (68 Kenmare Street); a margherita cheese slice,
    # confirmed via Slice ordering listing. Confirmed single
    # location.
    "NOLITA PIZZA": 375,
    # Flatiron deli/sandwich shop (1178 Broadway); a caprese sandwich,
    # confirmed via DoorDash listing. Confirmed single location.
    "NOM": 899,
    # Murray Hill Vietnamese restaurant (210 East 34th Street); rice
    # paper summer rolls, confirmed via UberEats listing. Confirmed
    # single location.
    "NOM NAM": 850,
    # Tribeca sandwich shop (179 Church Street); a Philly cheese
    # panini, confirmed via Tribeca Citizen coverage/menu. Confirmed
    # single location (relocated from a prior Hudson Square address,
    # not a second active one).
    "NOMAD": 1200,
    # NoMad hotel restaurant (11 East 31st Street), registered in
    # DOHMH with a double space as "NOMAD  DINER / ART NOMAD"; the
    # Arlo Hot Dog, confirmed via press/menu coverage. Confirmed
    # single location -- both named outlets belong to the one Arlo
    # NoMad hotel.
    "NOMAD  DINER / ART NOMAD": 1100,
    # NoMad tea shop (244 5th Avenue); scallion pancakes, confirmed via
    # res-discover.com menu. Explicitly checked against Nomad (the
    # Tribeca sandwich shop above) and Nomad Diner/Art Nomad --
    # confirmed unrelated ownership. Confirmed single location.
    "NOMAD TEA PARLOUR": 1000,
    # Inwood restaurant (3855 10th Avenue); tostón de pollo, confirmed
    # via Yelp/menu listing. Confirmed single location.
    "NOMAS RESTAURANT": 500,
    # East Village Vietnamese restaurant (128 East 4th Street); cha
    # gio pork (fried spring rolls), confirmed via menu listing.
    # Confirmed single location.
    "NON LA": 1000,
    # Chinatown restaurant (70 Mott Street); a scallion pancake,
    # confirmed via menupages listing. Confirmed single, well-known
    # location.
    "NOODLE VILLAGE": 975,
    # Restaurant (192 Mott Street); a Thai basil chop, confirmed via
    # menu listing. Confirmed single location.
    "NOODLELOVE": 1625,
    # Koreatown restaurant (46 West 36th Street); icy naengmyeon,
    # confirmed directly on the restaurant's own site
    # (noonanoodles.com). Confirmed single location.
    "NOONA NOODLES": 1700,
    # Public-access restaurant inside Nordstrom's NYC flagship store
    # (225 West 57th Street); a rustic cheddar chive biscuit,
    # confirmed via menu aggregators. Confirmed genuine walk-in public
    # venue, single location.
    "NORDSTROM BISTRO VERDE": 450,
    # Public-access restaurant inside Nordstrom's NYC flagship store
    # (225 West 57th Street); yeasted polenta fritters, confirmed via
    # res-menu.net listing. Named after chef Ethan Stowell's Seattle
    # restaurant "How to Cook a Wolf," but this exact "Wolf" concept
    # exists only at this one Manhattan location. Confirmed genuine
    # public venue, single location.
    "NORDSTROM WOLF": 2100,
    # Food-hall counter inside Shaver Hall (424 5th Avenue); a negi
    # toro hand roll, confirmed via menu listing. Confirmed single
    # location.
    "NORIHANA": 1500,
    # Chinatown restaurant (24 Elizabeth Street); a kimchi fried rice
    # cup, confirmed via UberEats listing. Confirmed single location.
    "NORIMEN": 1700,
    # Tribeca cocktail bar (458 Greenwich Street); a house cocktail
    # (Venetian Holiday Spritz), confirmed via aggregator happy-hour
    # listing. No other locations found, confirmed single location.
    "NORTH BAR": 2100,
    # West Village restaurant (103 Waverly Place); Wild Mushroom Soup,
    # confirmed on the restaurant's own current PDF menu. Confirmed
    # single location.
    "NORTH SQUARE": 1300,
    # East Village cafe (241 East 10th Street); a Durian Latte,
    # confirmed via aggregator/press menu listings. Confirmed single
    # location.
    "NOT AS BITTER": 850,
    # Midtown cocktail bar (1627 Broadway); a house cocktail, confirmed
    # via an Infatuation review plus aggregator menu. Confirmed single
    # location.
    "NOTHING REALLY MATTERS": 1800,
    # East Village noodle bar (71 1st Avenue); Dan Dan Chicken,
    # confirmed via Toast/Yelp menu listing. Confirmed single location.
    "NOUNOU NOODLE BAR": 2400,
    # West Village restaurant (137 Sullivan Street); a Saba Sandwich,
    # confirmed via an Infatuation/Resy review. Confirmed single
    # location.
    "NOURY": 2300,
    # Upper East Side pizzeria (1739 2nd Avenue); a whole Margherita
    # Pizza, confirmed via Slice.com listing. Confirmed single location.
    "NOVA PIZZA & GRILL": 3100,
    # Lower East Side cafe (30 Grand Street); Avocado Toast, confirmed
    # via aggregator menu listing. Confirmed single location.
    "NOW OR NEVER COFFEE": 700,
    # East Village bar (322 East 14th Street); a well drink (happy
    # hour), confirmed via lovehappyhour.com listing. Confirmed single
    # location.
    "NOWHERE": 400,
    # East Village restaurant (507 East 6th Street); the Legendary
    # Cheeseburger, confirmed via Yelp/aggregator menu. Confirmed
    # single location.
    "NOWON": 2300,
    # Chelsea omakase restaurant (458 West 17th Street); the omakase
    # tasting menu, confirmed via press coverage. Same ownership group
    # (Chef Nozomu Abe, also behind Sushi Noz and Noz Market) as the
    # next entry, but a distinct concept/address, consistent with how
    # NOBU's chain locations below are each priced individually.
    # Confirmed single location at this address.
    "NOZ 17": 19500,
    # Upper East Side omakase counter (1374 3rd Avenue); the classic
    # omakase counter menu, confirmed via OpenTable listing. Same
    # ownership group as Noz 17 (see above) but a distinct
    # concept/address. Confirmed single location at this address.
    "NOZ MARKET": 9000,
    # Upper East Side ramen shop (339 East 75th Street); a Kyoto ramen
    # bowl, confirmed via Yelp/aggregator menu. Confirmed single
    # location.
    "NR": 1700,
    # Chelsea Thai cafe (48 West 27th Street); the Signature Blend Thai
    # Tea Latte, confirmed via DoorDash/order.online menu. Confirmed
    # single location.
    "NUAR": 784,
    # East Village restaurant (125 1st Avenue); a Crispy Chicken
    # Sandwich, confirmed via current press/Yelp menu. Confirmed single
    # location.
    "NUDIBRANCH": 1700,
    # Washington Heights restaurant (1047 Saint Nicholas Avenue);
    # Mofongo, confirmed via menu-aggregator listing (listed online as
    # "El Nuevo Rincon Del Sabor," same business). Confirmed single
    # location.
    "NUEVO RINCON DEL SABOR": 1500,
    # East Village pizzeria (105 East 9th Street); a cheese slice,
    # confirmed on the restaurant's own official menu. Confirmed single
    # location.
    "NUOVO YORK PIZZA": 400,
    # Lower East Side bar (106 Norfolk Street); an Espresso Martini,
    # confirmed on the restaurant's own official menu. Confirmed single
    # location.
    "NURSE BETTIE": 1500,
    # West Village restaurant (154 West 13th Street); Ceviche Clasico,
    # confirmed via NYC Tourism/press coverage. Confirmed single
    # location.
    "NUYORES": 2900,
    # West Village pizzeria (12 Perry Street); a whole cheese pie,
    # confirmed via Slice.com listing. Different Manhattan address from
    # the similarly-named "NY Fresh Pizza" below -- checked, not
    # assumed related. Confirmed single location.
    "NY 99 CENTS FRESH PIZZA": 700,
    # Flatiron hotel (5 Madison Avenue); the Dry Aged Burger from the
    # hotel's Michelin-starred restaurant, The Clocktower, confirmed on
    # the restaurant's own official PDF menu. Public-access restaurant
    # (open to walk-in non-guests via Resy/OpenTable), treated as
    # single-location per project convention for hotel restaurants.
    "NY EDITION HOTEL": 3600,
    # Lafayette Street pizzeria (109B Lafayette Street); a cheese
    # slice, confirmed via Yelp listing. Confirmed single location.
    "NY FRESH PIZZA": 100,
    # Upper East Side bagel shop (1070 2nd Avenue); a bagel with cream
    # cheese, confirmed via allmenus.com listing. Confirmed single
    # location.
    "NY JUMBO BAGELS": 575,
    # SoHo cafe (447 Broadway); a croissant sandwich, confirmed via
    # aggregator listing. Confirmed single location.
    "NY SOHO COFFEE": 750,
    # Lower East Side falafel shop (201 Allen Street); the Classic
    # Falafel Sandwich, confirmed via menupages.com listing. Confirmed
    # single location.
    "NYC FALAFEL CO.": 1095,
    # Midtown restaurant (245 West 46th Street); Jerk Chicken with
    # Jasmine Rice, confirmed via UberEats/DoorDash menu. Confirmed
    # single location.
    "NYC MULTICULTURAL KITCHEN": 1200,
    # East Village restaurant (20 Avenue A); a Margherita Pizza,
    # confirmed via aggregator listing. Confirmed single location.
    "NYC PIZZA & FRIED CHICKEN": 1899,
    # Murray Hill pizzeria (390 3rd Avenue); a Neapolitan slice,
    # confirmed via Slice.com listing. Confirmed single location.
    "NYC PIZZA KITCHEN": 420,
    # Little Italy restaurant (199 Grand Street, Michelin Bib Gourmand);
    # Nyonya Satay, confirmed via SinglePlatform/menupages menu.
    # Confirmed single location.
    "NYONYA": 1695,
    # Chelsea pub (518 West 30th Street); Espresso Rubbed Chicken
    # Wings, confirmed on the restaurant's own official menu. Confirmed
    # single location.
    "O'TOOLE'S WAY": 1500,
    # Koreatown restaurant (9 West 32nd Street); DonKatSu, confirmed via
    # restaurant's own site/DoorDash menu. Confirmed single location.
    "O2 HOT STONE HOUSE": 2999,
    # Chelsea restaurant (101B West 14th Street); the Oases Burger,
    # confirmed via restaurant's own site/aggregator menu. Confirmed
    # single location.
    "OASES": 2800,
    # Chelsea French bistro (245 West 29th Street); Escargots de
    # Bourgogne, confirmed on the restaurant's own official menu.
    # Confirmed single location.
    "OCABANON": 1900,
    # Flatiron restaurant (233 Park Avenue South); Oysters & Caviar
    # (happy hour), confirmed via aggregator/press coverage. Operated by
    # Toptable Group (Vancouver) as its sole US restaurant -- their
    # other properties are different concepts/names, not a replicated
    # brand. Confirmed single location.
    "OCEANS": 5200,
    # NoMad Korean-Chinese restaurant (1 East 33rd Street); Jajangmyeon,
    # confirmed on the restaurant's own official menu. Confirmed single
    # location.
    "OCTO": 1595,
    # Seasonal beer garden at the World Trade Center (33 Vesey Street);
    # a Bratwurst, confirmed via the venue's official WTC page.
    # Confirmed single location.
    "OCULUS BEER GARDEN": 1200,
    # Midtown location of Nobu Matsuhisa's chain (40 W 57th St); Black Cod
    # with Miso, the chain's signature dish, confirmed on the restaurant's
    # own current menu PDF.
    "NOBU FIFTY SEVEN": 5200,
    # Tribeca/Downtown Nobu location (195 Broadway, the original NYC
    # Nobu); same signature Black Cod with Miso, confirmed on the
    # restaurant's own current menu PDF.
    "NOBU": 5200,
    # East Village Hawaiian-inspired restaurant; Mochiko Fried Chicken
    # (half order), confirmed on the restaurant's own menu and
    # corroborated by delivery listings.
    "NOREETUH": 3000,
    # Lower East Side ramen shop; a standard bowl (Jidori Chicken or XO
    # Miso ramen, both the same price), confirmed on the restaurant's
    # own current menu.
    "NAKAMURA": 2000,
    # Bowery/Chinatown omakase-only sushi counter; the seasonal edomae
    # sushi omakase (14 courses, before tax/tip) -- confirmed via Resy's
    # own booking page after an initial search turned up stale, lower
    # figures from an older pre-rebrand menu structure.
    "NAKAJI": 36500,
    # West Village restaurant (89 Greenwich Avenue); gelato, confirmed
    # directly on the restaurant's own official site (single-source
    # exception -- no WebSearch available this round to corroborate);
    # overall a dinner-menu restaurant, cheapest confirmed item is this
    # dessert.
    "NEREA": 1200,
    # Midtown East Greek seafood restaurant; the pan-seared Faroe Island
    # salmon, confirmed directly on the restaurant's own current menu.
    "NERAI": 4000,
    # Koreatown Korean BBQ restaurant (33 years, NYC's oldest); the Gal
    # Bi Tang (short rib soup), confirmed directly on the restaurant's
    # own current menu.
    "NEW WONJO": 2995,
    # Upper West Side French-Mediterranean bistro; a mid-range dinner
    # entree, confirmed directly on the restaurant's own current menu.
    "NICE MATIN": 3400,
    # Hell's Kitchen Italian trattoria; the Paccherri pasta, confirmed
    # directly on the restaurant's own current menu.
    "NIZZA": 2600,
    # Upper West Side cocktail bar/restaurant; the Spicy Chicken
    # Sandwich, confirmed directly on the restaurant's own current menu.
    "NOBODY TOLD ME": 2100,
    # Gramercy/Rose Hill Italian restaurant; the Roasted Chicken,
    # confirmed directly on the restaurant's own current menu.
    "NOVITA": 3200,
    # Chinatown, Manhattan well-known cheap Vietnamese restaurant; Pho
    # Tai (basic/cheapest beef pho), corroborated on the restaurant's
    # own site and a menu-aggregator listing.
    "NHA TRANG ONE": 1195,
    # Historic Chinatown dim sum parlor (13 Doyers Street) -- same
    # business as "Nom Wah Tea Parlor," America's oldest dim sum parlor
    # since 1920; the Original Egg Roll, confirmed via Yelp's menu
    # listing and corroborated by delivery-platform aggregator pricing.
    "NOM WAH RESTAURANT": 850,
    # East Village Vietnamese restaurant (85 2nd Avenue); Nuoc Mam
    # Wings, confirmed on the restaurant's own current menu.
    "NGON VIETNAMESE KITCHEN": 1500,
    # Upper East Side Italian trattoria (354 East 84th Street); tied
    # cheapest items (stuffed mushrooms / clam soup), confirmed on
    # Yelp's menu listing.
    "NICA TRATTORIA": 1800,
    # Lower East Side restaurant (217 Bowery); Steak Au Poivre, a
    # mid-range entree, confirmed on the restaurant's own current menu
    # PDF.
    "MAISON NUR": 5900,
    # West Village Italian trattoria (Keith McNally); Tagliatelle alla
    # Bolognese, confirmed directly on the restaurant's own current menu.
    "MORANDI": 2500,
    # Seaport smash-burger spot; the Single Dip burger, confirmed
    # directly on the restaurant's own current menu.
    "MISTER DIPS": 995,
    # Tribeca Portuguese-Chinese restaurant/bar; the Grilled Skirt
    # Steak, confirmed directly on the restaurant's own current menu.
    "MACAO TRADING COMPANY": 3900,
    # Flatiron Michelin-starred Korean tasting-menu restaurant; the
    # 5-course dinner prix-fixe -- converging recent press/review sources
    # cite $155, flagged since direct official-site confirmation wasn't
    # possible and one account noted a recent increase from $150.
    "OIJIMI": 15500,
    # Midtown seafood restaurant; the Seared Halibut, confirmed directly
    # on the restaurant's own current dinner menu.
    "OCEANA": 5400,
    # Upper East Side French brasserie; Herb-roasted Heritage Chicken,
    # confirmed directly on the restaurant's own current dinner menu.
    "ORSAY": 3800,
    # Theater District Italian restaurant (since 1983); Pappardelle
    # Bolognese, confirmed directly on the restaurant's own current
    # menu.
    "ORSO": 3000,
    # Chelsea ice cream shop (141 8th Ave); a single scoop, corroborated
    # across two independent secondhand sources ($5-$5.50) since no
    # official pricing page was found.
    "ODDFELLOWS ICE CREAM CO.": 500,
    # Tribeca New American restaurant in a townhouse; the tasting menu,
    # confirmed directly on the restaurant's own current menu.
    "ONE WHITE STREET": 12500,
    # Curry Hill South Indian vegetarian restaurant (103 Lexington
    # Avenue); a Papadam appetizer, confirmed on the restaurant's own
    # current menu.
    "PONGAL": 295,
    # Meatpacking District French bistro; Bar Steak Frites, confirmed on
    # the restaurant's own current menu.
    "PASTIS": 4100,
    # Historic Midtown Italian restaurant (Sinatra's favorite, NOT the
    # Patsy's Pizzeria chain); Spaghetti and Meatballs, corroborated
    # across two independent searches.
    "PATSY'S ITALIAN RESTAURANT": 3200,
    # Greenwich Village Belgian fries shop (128 MacDougal Street); the
    # Regular Frites, confirmed on the restaurant's own official menu.
    "POMMES FRITES": 900,
    # Nolita pizzeria famous for its Spicy Spring square; a regular
    # square slice, corroborated across two independent secondhand
    # sources since the official site and delivery platforms sell only
    # whole pies.
    "PRINCE STREET PIZZA": 500,
    # Historic Gramercy tavern, one of NYC's oldest bars; the Gramercy
    # Burger with fries, sourced from the restaurant's own online
    # ordering platform.
    "PETE'S TAVERN": 2500,
    # West Village Italian restaurant; the pan-fried organic chicken
    # breast (Pollo alla Milanese), confirmed directly on the
    # restaurant's own current dinner menu PDF.
    "PALMA": 4100,
    # Upper West Side Italian restaurant (316 Columbus Avenue); a hot
    # chocolate with whipped cream, confirmed on the restaurant's own
    # current menu as the cheapest clearly-priced item.
    "PAPPARDELLA": 700,
    # Nolita wood-fired pizza/Italian restaurant; the Margherita pizza,
    # confirmed directly on the restaurant's own current menu.
    "PASQUALE JONES": 2500,
    # Upper East Side kosher deli (since 1956); the pastrami sandwich,
    # corroborated across multiple independent sources since the
    # official site publishes no itemized prices.
    "PASTRAMI QUEEN": 2995,
    # Columbus Circle Michelin 3-star restaurant (chef Thomas Keller);
    # the nine-course tasting menu, corroborated across multiple
    # independent sources since the official site's menu page is
    # currently in transition with no price shown.
    "PER SE": 42500,
    # East Village Greek restaurant; poached salmon over spinach-rice
    # pilaf, confirmed directly on the restaurant's own current dinner
    # menu.
    "PYLOS": 3400,
    # Upper East Side/Carnegie Hill Italian restaurant; breaded chicken
    # breast with arugula and tomato salad (Petto di Pollo Milanese),
    # confirmed directly on the restaurant's own current menu.
    "PAOLA'S": 3800,
    # Upper West Side modern Chinese/dim sum restaurant; "Pac Man" Shrimp
    # Dumplings (4pcs), confirmed on the restaurant's own online ordering
    # menu for this specific (2170 Broadway) location -- other RedFarm
    # locations price the same dish differently.
    "REDFARM": 2100,
    # Midtown food-hall pizzeria (1 Penn Plaza), from the Roberta's
    # Brooklyn pizza group; a Rosso Pizza (vegan, tomato/garlic/oregano),
    # corroborated across two independent menu-aggregator listings
    # ($17-$18).
    "ROBERTA'S": 1800,
    # SoHo classic French bistro, open since 1975; Steak Prime Naturel au
    # Poivre with hand-cut pommes frites, confirmed on the restaurant's
    # own current dinner menu.
    "RAOUL'S": 6400,
    # Nolita Italian-American pizzeria/restaurant; the trademarked
    # Tie-Dye pizza (small), corroborated across multiple independent
    # searches referencing the restaurant's own site.
    "RUBIROSA": 3300,
    # Lower East Side bagels-and-appetizing sit-down cafe (sister
    # location of the historic Houston St. shop); Bagel & Schmear
    # (bagel with cream cheese), confirmed directly on the
    # restaurant's own current menu.
    "RUSS & DAUGHTERS CAFE": 550,
    # Grand Central Terminal (Vanderbilt Hall) location of the
    # historic Jewish appetizing counter; Bagel & Schmear (butter or
    # cream cheese), confirmed on the restaurant's own current
    # company-wide ordering menu.
    "RUSS & DAUGHTERS 34TH ST.": 550,
    # Famous 24-hour East Village candy store/counter (since 1974), 113
    # Avenue A; the classic egg cream, corroborated across multiple
    # delivery-platform listings.
    "RAY'S CANDY STORE": 400,
    # Midtown modern steakhouse; 8oz Filet Mignon, a representative
    # mid-range steak (not the cheapest or priciest on the menu),
    # confirmed on the restaurant's own current dinner menu.
    "QUALITY MEATS": 6200,
    # Midtown Italian steakhouse (Quality Branded group, same team as
    # Quality Meats); the Black Truffle Cacio e Pepe pasta, confirmed
    # directly on the restaurant's own current menu.
    "QUALITY ITALIAN STEAKHOUSE": 4500,
    # Midtown brasserie (Quality Branded group); the 12 oz Filet
    # Mignon, confirmed directly on the restaurant's own current
    # dinner menu.
    "QUALITY BISTRO": 7200,
    # Upper East Side classic French bistro; the Boeuf Bourguignon,
    # confirmed directly on the restaurant's own current menu.
    "QUATORZE": 4500,
    # Hudson Yards New American restaurant; the Pan Seared Salmon,
    # confirmed directly on the restaurant's own current dinner menu
    # PDF.
    "QUEENSYARD": 4000,
    # Marcus Samuelsson's Harlem restaurant (shares its building/name
    # with the separate Ginny's Supper Club nightlife venue downstairs);
    # the Yardbird Fried Chicken (2pc), corroborated across two
    # independent searches.
    "RED ROOSTER HARLEM / GINNY'S SUPPER CLUB": 3400,
    # Flatiron District Northern Italian restaurant (Emilia-Romagna
    # cuisine); Tortello di Zucca (honeynut squash, amaretti & sage),
    # confirmed directly on the restaurant's own current dinner menu.
    "REZDORA": 2800,
    # SoHo outpost of the famous Rome deli/restaurant (Roscioli); Cacio
    # e Pepe (Tagliolini with Pecorino Romano DOP), confirmed directly
    # on the restaurant's own current a la carte menu PDF.
    "ROSCIOLI NYC": 2900,
    # East Village Italian pizzeria/restaurant (build-your-own-pasta
    # concept); the dinner prix-fixe (family-style appetizers, wine/beer/
    # sangria, one main course), confirmed directly on the restaurant's
    # own current site.
    "SAN MARZANO": 5800,
    # West Village Michelin-starred South Indian restaurant; Dindigul
    # Biryani (goat), a representative mid-range main (menu mains range
    # $36-$54, plus one $145 shared crab special), confirmed directly on
    # the restaurant's own current menu.
    "SEMMA": 4200,
    # Famous quirky diner inside Essex Market, Lower East Side; Gumbo
    # (vegetarian okra soup), the cheapest confirmable food item
    # (excluding drinks) on its large, idiosyncratic menu, corroborated
    # across two independent secondhand sources.
    "SHOPSIN'S": 900,
    # Unmarked NoHo/Greenwich Village Japanese omakase restaurant; the
    # standard Sushi Omakase (~18 courses, excludes tax/gratuity),
    # corroborated across multiple independent food-press sources
    # since the restaurant's own site publishes no price.
    "SHUKO": 27000,
    # Upscale Midtown East Chinese restaurant; Hunan Filet Mignon,
    # confirmed directly on the restaurant's own current dinner menu.
    "SHUN LEE PALACE": 4200,
    # Lower East Side cheap slice shop (house-milled flour); the
    # Original cheese slice, confirmed directly on the restaurant's
    # own current dine-in menu.
    "SCARR'S PIZZA": 450,
    # East Village (83 St Marks Place) neighborhood pizzeria; regular
    # cheese slice, corroborated across multiple independent
    # secondhand delivery/ordering-platform listings since no
    # standalone official restaurant site with menu pricing was found.
    "STROMBOLI PIZZA": 425,
    # East Village/Lower East Side (116 Stanton St) Greek fast-casual
    # institution; a basic chicken or pork souvlaki pita, confirmed
    # directly on the restaurant's own current menu.
    "SOUVLAKI GR": 875,
    # Greenwich Village (NYU area) well-known cheap Vietnamese spot;
    # the S.S. Classic banh mi, confirmed directly on the restaurant's
    # own current menu.
    "SAIGON SHACK": 1095,
    # Historic Midtown East steakhouse (opened 1966, site of the 1985
    # Gotti assassination); Filet Mignon, corroborated across multiple
    # independent delivery-platform listings since the restaurant's
    # own menu is PDF-only with no extractable price text.
    "SPARKS STEAKHOUSE": 7995,
    # East Village location of the Michelin-starred Hong Kong dim sum
    # chain; the Baked BBQ Pork Bun, a signature single dish (not a full
    # multi-dish dim sum order) -- Yelp-sourced restaurant menu listing.
    # Nolita taco restaurant (this specific location's delivery
    # listings, distinct from the general chain-wide menu); basic Al
    # Pastor Taco, corroborated across multiple independent secondhand
    # delivery-platform listings for this exact address since the
    # official site shows no location-specific pricing.
    "TACOMBI AT FONDA NOLITA": 649,
    # Midtown West cheap taqueria; a basic taco (chicken/al pastor/
    # carnitas), corroborated across two independent secondhand
    # sources (a close but distinct Yelp figure of $3.68 was not used).
    "TAQUERIA DIANA": 400,
    "TIM HO WAN": 995,
    # Nolita Italian-American restaurant (chefs Rich Torrisi and Mario
    # Carbone's namesake spot); Tortellini Pomodoro, a representative
    # mid-range pasta, Yelp-sourced restaurant menu listing.
    "TORRISI": 2900,
    # Midtown yakitori restaurant; the Chef's Omakase, confirmed via a
    # Yelp-hosted restaurant menu listing.
    "TORISHIN": 6500,
    # Tribeca upscale Indian restaurant; Chicken Tikka Masala, a
    # representative mid-range main, confirmed directly on the
    # restaurant's own current a la carte menu.
    "TAMARIND TRIBECA": 3500,
    # East Village Japanese restaurant/sushi bar; Black Cod (broiled,
    # miso-infused), confirmed directly on the restaurant's own
    # current menu page.
    "TAKAHACHI": 1700,
    # Tribeca location of the Takahachi restaurant group (separate
    # DOHMH listing from the East Village location); Black Cod
    # appetizer (grilled, saikyo miso-marinated), confirmed directly
    # on the restaurant's own current menu page.
    "TAKAHACHI TRIBECA": 1800,
    # Midtown East large-format Asian fusion restaurant/nightclub;
    # Crispy Orange Chicken, confirmed directly on the restaurant's
    # own current menu page.
    "TAO UPTOWN": 4300,
    # West Village New American restaurant, former speakeasy/celebrity
    # hangout; Waverly Chicken Pot Pie, confirmed directly on the
    # restaurant's own current menu PDF.
    "THE WAVERLY INN": 2900,
    # Midtown Italian restaurant across from Carnegie Hall; Margherita
    # pizza (burrata mozzarella, pomodoro, basil), confirmed directly
    # on the restaurant's own current dinner menu page.
    "TRATTORIA DELL'ARTE": 2800,
    # Iconic Little Italy seafood/Italian-American restaurant (site of
    # the 1972 Joey Gallo mob hit); Linguine and Clam Sauce, confirmed
    # directly on the restaurant's own current food menu page.
    "UMBERTO'S CLAM HOUSE": 2800,
    # East Village/Lower East Side Neapolitan pizzeria (chef Anthony
    # Mangieri); Margherita pizza, confirmed directly on the
    # restaurant's own current menu page.
    "UNA PIZZA NAPOLETANA": 4000,
    # Union Square Hospitality Group flagship (Danny Meyer's original
    # restaurant); Chicken Paillard, a representative mid-range entree,
    # confirmed directly on the restaurant's own current menu.
    "UNION SQUARE CAFE/ DAILY PROVISIONS": 3400,
    # Upper East Side Thai restaurant; Pad Thai, corroborated across
    # multiple independent delivery-platform listings since the
    # restaurant's own site has an expired SSL certificate and cannot
    # be fetched.
    "UP THAI": 1900,
    # Flatiron Italian-American restaurant; Rigatoni, a representative
    # mid-range pasta, confirmed directly on the restaurant's own current
    # menu.
    "UPLAND": 2600,
    # East Village craft beer and oyster bar/seafood restaurant;
    # Cioppino, confirmed directly on the restaurant's own current menu
    # (prices noted as subject to daily market change).
    "UPSTATE CRAFT BEER & OYSTER BAR": 2300,
    # West Village Italian restaurant; Tonnarelli Cacio e Pepe, confirmed
    # directly on the restaurant's own current (plain-text) menu.
    "VIA CAROTA": 2700,
    # NoHo Italian restaurant; Spaghetti Cacio e Pepe, confirmed directly
    # on the restaurant's own current PDF dinner menu.
    "VIC'S": 2300,
    # Historic Midtown Cuban restaurant; Ropa Vieja, their signature dish,
    # confirmed directly on the restaurant's own current menu.
    "VICTOR'S CAFE": 3900,
    # East Village historic Italian bakery/pasticceria (operating since
    # 1894); New York Cheesecake plain slice, corroborated across
    # multiple independent secondhand delivery-menu listings since the
    # official site only sells whole cakes online.
    "VENIERO'S BAKERY": 800,
    # VESELKA (East Village, 144 Second Avenue) was priced here at
    # $12.00 (a six-pierogi vegetarian bowl) in an early batch, but
    # batch 138's research found a confirmed second active Manhattan
    # location, Veselka Grand Central -- removed as a real
    # multi-location chain the original research didn't catch.
    # Upper East Side Italian cafe; Lo Spazzino panino (roast pork,
    # arugula, provolone, caper sauce), a representative mid-range
    # specialty panino, confirmed directly on the restaurant's own
    # current menu.
    "VIA QUADRONNO": 1600,
    # Murray Hill Italian-Croatian restaurant; Tortellini alla Berulia
    # (ring-shaped cheese-filled pasta in light cream bolognese with
    # mushrooms), confirmed directly on the restaurant's own current
    # menu.
    "VILLA BERULIA": 2900,
    # Chinatown cart-style roast-meats-over-rice institution (79
    # Chrystie Street); small Roast Pork Rice, the official site's own
    # listed starting price.
    "WAH FUNG 1 FAST FOOD": 550,
    # Old-school Cantonese restaurant, Chinatown (17 Mott Street,
    # distinct DOHMH listing from "Wo Hop Next Door" at 15 Mott); the
    # small wonton soup, confirmed directly on the restaurant's own
    # current menu.
    "WO HOP 17": 450,
    # West Village Viennese-inspired wine bar and cocktail bar, Wallsé's
    # casual sister location; Mushroom Spätzle (corn, peas, chives),
    # confirmed directly on the restaurant's own current menu.
    "WALLSE NEXT DOOR": 2000,
    # Lower East Side natural-wine bar and small-plates restaurant;
    # Beef Tartare (umeboshi, walnut pesto, potato crisp), confirmed
    # directly on the restaurant's own current menu page.
    "WILDAIR": 2300,
    # West Village gastropub; Fried Chicken Sandwich, confirmed
    # directly on the restaurant's own current dinner menu.
    "WILFIE & NELL": 1900,
    # Lower East Side/Chinatown Cantonese wonton-noodle institution;
    # Shrimp & Pork Wonton Noodle (lunch), corroborated across
    # multiple independent secondhand menu listings since no official
    # pricing page was found.
    "WU'S WONTON KING": 1049,
    # Park Avenue steakhouse (Wolfgang Zwiener); Filet Mignon,
    # confirmed directly on the restaurant's own current dinner menu
    # for this NYC location.
    "WOLFGANG'S STEAK HOUSE": 7995,
    # Upper East Side location of a NYC sushi chain; Sushi Deluxe (9pcs +
    # roll), a representative mid-range set (not the cheapest regular set
    # or priciest $230 sashimi omakase), confirmed directly on the
    # restaurant's own current menu for this specific location.
    "SUSHI OF GARI, UPPER EAST SIDE": 6000,
    # Historic Union Square sushi restaurant; the Omakase Sushi (10
    # seasonal pieces with soup), confirmed directly on the restaurant's
    # own current menu.
    # Williamsburg, Brooklyn upscale Mexican restaurant; Chef's Tasting
    # Menu ($55/person, 9 savory dishes + 2 desserts), corroborated
    # across multiple independent secondhand sources since the official
    # site is unreachable (expired certificate) and individual a-la-
    # carte item prices conflicted across delivery platforms.
    "YAMA": 6800,
    # Lower East Side izakaya; a Chirashi bowl (lower end of the $35-$62
    # range), confirmed directly on the restaurant's own current menu.
    # Historic Lower East Side knish bakery (current Houston St.
    # location since 1910); Potato Knish, corroborated across multiple
    # independent secondhand delivery/menu listings since the official
    # site publishes no prices.
    "YONAH SHIMMEL'S KNISH BAKERY": 550,
    "YOPPARAI": 3500,
    # East Village Latin American restaurant and bar; Churrasco, a
    # 12oz grilled skirt steak with chimichurri and mashed potatoes,
    # confirmed directly on the restaurant's own current dinner menu.
    "YUCA BAR & RESTAURANT": 4100,
    # José Andrés' Eastern Mediterranean mezze restaurant at The Ritz-
    # Carlton New York, NoMad (whose menu also serves the hotel's
    # in-room dining); Falafel (crispy chickpea fritters, turmeric
    # pickles, cherry tomato, tahini), confirmed directly on the
    # restaurant's own current lunch menu.
    "ZAYTINYA & IN ROOM DINING": 1400,
    # Murray Hill upscale Japanese izakaya restaurant (international
    # group, sole NYC location); Grilled Scallops with pickled plum,
    # shiso, and mentaiko butter, a representative mid-range robata
    # dish, confirmed directly on the restaurant's own current menu.
    "ZUMA NEW YORK": 2800,
    # Upper East Side Mediterranean restaurant; Roasted Chicken, a
    # representative mid-range entree, confirmed directly on the
    # restaurant's own current dinner menu.
    "AMALI / SOPRA": 3900,
    # Greenwich Village Italian restaurant (chef Mario Batali's former
    # flagship); Pappardelle alla Bolognese, a representative mid-range
    # pasta, confirmed directly on the restaurant's own current menu.
    "BABBO": 3400,
    # Chelsea Asian fusion restaurant (Stephen Starr); Tangerine Chicken,
    # a representative shareable main at the lower end of the $36-$80
    # range, confirmed directly on the restaurant's own current menu.
    "BUDDAKAN": 3600,
    # Historic Tribeca American comfort food restaurant; Fried Chicken
    # (half chicken), confirmed directly on the restaurant's own current
    # dinner menu.
    "BUBBY'S": 2600,
    # West Village American bistro; a mid-range fish entree, confirmed
    # directly on the restaurant's own current menu (entrees $24-$56
    # across service periods).
    "CAFE CLUNY": 3900,
    # SoHo American/Italian restaurant; Tagliatelle with veal and pork,
    # a representative mid-range pasta, confirmed directly on the
    # restaurant's own current dinner menu.
    "CHARLIE BIRD": 2800,
    # Two-Michelin-star Upper East Side French fine dining; three-course
    # vegetarian prix fixe, confirmed directly on the restaurant's own
    # current menu (also offered non-vegetarian at the same $195 price).
    # Chinatown, Manhattan Shanghainese soup-dumpling institution
    # (cash-only, no official site); 8-piece Steamed Pork Tiny Buns,
    # corroborated across multiple independent secondhand
    # delivery/menu listings.
    "DELUXE GREEN BO": 425,
    "DANIEL": 19500,
    # Historic Financial District steakhouse (since 1837); the signature
    # Delmonico Ribeye (18oz), confirmed directly on the restaurant's own
    # current menu.
    "DELMONICO'S": 9500,
    # Chinatown Bib Gourmand dim sum restaurant (5 East Broadway); pork
    # spring rolls (3pcs), the cheapest dim sum item, corroborated
    # across two independent secondhand menu listings.
    "DIM SUM GO GO": 650,
    # East Village dumpling counter (100 St Marks Place); a basic
    # 6-piece pork, veggie, or chicken dumpling order, confirmed on the
    # restaurant's own official site and corroborated by secondhand
    # delivery-platform listings.
    "DUMPLING MAN": 825,
    # SoHo bakery famous for inventing the Cronut; one Cronut pastry at
    # in-store pickup price (includes NYC sales tax), confirmed on the
    # bakery's own official pre-order site.
    "DOMINIQUE ANSEL BAKERY": 844,
    # SoHo American restaurant; AC's Famous Hot Fried Chicken, the
    # restaurant's signature dish, confirmed directly on its own current
    # dinner menu.
    "THE DUTCH": 3600,
    # Historic Chelsea diner (since 1946); the Empire Special Blend
    # Burger, confirmed directly on the restaurant's own current menu.
    "EMPIRE DINER": 2400,
    # Famous Times Square singing-waiter diner; Eggs Benedict, a
    # representative mid-range classic, confirmed directly on the
    # restaurant's own current breakfast menu (served all day).
    "ELLEN'S STARDUST DINER": 2195,
    # Clinton Hill pizzeria (chef Matt Hyland); the signature Emily
    # pizza (white pizza with pistachio and truffle), confirmed directly
    # on the restaurant's own current menu.
    "EMILY": 2600,
    # Nearly century-old Spanish restaurant/bar at the Hotel Chelsea;
    # Paella de Mariscos, confirmed directly on the restaurant's own
    # current menu.
    "EL QUIJOTE / LOBBY BAR AT THE HOTEL CHELSEA": 5800,
    # Historic Lower East Side American tavern (in Freeman Alley);
    # Heritage Pork Chop, confirmed directly on the restaurant's own
    # current menu.
    "FREEMANS": 4700,
    # West Village American bistro; Grilled Chicken with Cabbage and
    # Anchovy Dressing, a representative mid-range main, confirmed
    # directly on the restaurant's own current dated (November 2026)
    # dinner menu PDF.
    "FEDORA": 3800,
    # Flatiron District New American restaurant (Danny Meyer); the Tavern
    # Burger from the casual Tavern side, confirmed directly on the
    # restaurant's own current menu.
    "GRAMERCY TAVERN": 3600,
    # Michelin-starred Midtown French/Alsatian fine dining (Bryant Park);
    # the dinner 3-course prix fixe, confirmed directly on the
    # restaurant's own current menu.
    "GABRIEL KREUTHER": 20000,
    # Hudson Yards New American restaurant; the Greywind Burger,
    # confirmed directly on the restaurant's own current menu.
    "GREYWIND": 3400,
    # Flagship Midtown halal cart-turned-restaurant; Chicken Platter
    # (regular size), corroborated across multiple independent
    # secondhand delivery-platform listings since the official site
    # displays no prices.
    "THE HALAL GUYS": 1300,
    # East Village Tuscan-American farm-to-table restaurant (Marco
    # Canora); the Maccheroni (pork ragu, whipped ricotta, rosemary),
    # confirmed directly on the restaurant's own current dinner menu.
    "HEARTH": 3200,
    # Harlem gastropub; the Truffle Burger, confirmed directly on the
    # restaurant's own current menu.
    "HARLEM TAVERN": 1900,
    # Times Square Irish pub (156 West 44th Street); French Onion Soup,
    # confirmed via the restaurant's own menu site. Confirmed single
    # location.
    "O'DONOGHUE'S": 1000,
    # Financial District pub/restaurant (120 Cedar Street); O'Hara's
    # Classic Burger, confirmed via an aggregator menu summary.
    # Confirmed single location (checked against the unrelated,
    # differently-named "Gabby O'Hara's").
    "O'HARA'S": 1095,
    # Little Italy restaurant (174 Grand Street); Tex Mex Tortilla Soup,
    # confirmed via allmenus.com. Confirmed single location.
    "O'NIEAL'S": 900,
    # Pub across from Madison Square Garden (220 West 31st Street);
    # Calamari, confirmed via aggregated listings. Confirmed single
    # location.
    "OBRIENS": 1595,
    # Brazilian cafe (482 Avenue of the Americas); Pao de Queijo,
    # confirmed via aggregated menu. Confirmed single location.
    "OCAFE": 300,
    # SoHo restaurant (45 Mercer Street); Popcorn Chicken, confirmed via
    # press coverage and Yelp. Confirmed single location.
    "ODD SISTER": 1800,
    # Pier 57 restaurant (25 11th Avenue, City Winery Group); Fluke
    # Crudo, confirmed via restaurant reviews. Confirmed single
    # location -- an aggregator's "Jersey City" listing for the same
    # name wasn't corroborated anywhere else and is treated as a
    # mismatched listing, not a second site.
    "OFCORSICA": 2300,
    # Greenwich Village sports bar (109 MacDougal Street); Hot Dog,
    # confirmed via the restaurant's own site and allmenus. Confirmed
    # single location.
    "OFF THE WAGON": 399,
    # East Village bar (94 Avenue A); Mac and Cheese Bites, confirmed
    # via Yelp menu. Confirmed single location.
    "OFFSIDE": 1000,
    # West Village restaurant (113 7th Avenue South); Elote, confirmed
    # via menupages.com. Confirmed single location (some aggregators
    # list it as temporarily closed; a more recent Yelp listing shows
    # active hours, consistent with trusting the most current source).
    "OFRENDA": 600,
    # East Village Japanese restaurant (36 East 4th Street); Edamame,
    # confirmed via delivery-platform aggregate menu. Confirmed single
    # location -- a same-named Miami restaurant and an unrelated
    # Wikipedia entry for "Ogawa (restaurant)" are different businesses.
    "OGAWA": 650,
    # East Village Korean restaurant (9 St Marks Place); Kimchi,
    # confirmed via allmenus.com. Confirmed single location.
    "OH TAISHO": 650,
    # Kips Bay sushi spot (230 East 29th Street); Miso Soup, confirmed
    # via menupages.com. Confirmed single location.
    "OISHI BAY SUSHI": 420,
    # Midtown East restaurant (135 East 45th Street); Vegetable Ramen,
    # confirmed via a delivery-platform aggregate listing. Confirmed
    # single location.
    "OKI POKE & RAMEN": 1400,
    # Greenwich Village Japanese restaurant (216 Thompson Street);
    # California Roll, confirmed via aggregated menu listings. Confirmed
    # single location.
    "OKINII": 800,
    # SoHo cafe (110 Thompson Street); an Omelette, confirmed via the
    # restaurant's own site. Confirmed single location.
    "OLD FASHION CAFE": 999,
    # Meatpacking District steakhouse (56 9th Avenue, since 1868); Prime
    # Rib on the Bone, confirmed via Wikipedia, which also confirms the
    # former Atlantic City and Las Vegas branches have both closed,
    # leaving only this Manhattan flagship active.
    "OLD HOMESTEAD": 9350,
    # Upper West Side diner (148 West 67th Street); the Old John's
    # Burger, confirmed via press coverage and Yelp. Confirmed single
    # location.
    "OLD JOHN'S DINER": 1600,
    # Seaport pub (170 John Street); Porterhouse Chips, confirmed via
    # the restaurant's own menu. Confirmed single location.
    "OLD MATES": 1000,
    # Greenwich Village Georgian restaurant (174 Bleecker Street);
    # Khinkali (Mushroom), confirmed via menupages.com. Confirmed single
    # location -- an alternate "tbilisigarden.com" domain is the same
    # business, not a second site.
    "OLD TBILISI GARDEN": 1400,
    # Flatiron District historic bar (45 East 18th Street, since 1892);
    # Chili (cup), confirmed via aggregated menu listings. Confirmed
    # single location.
    "OLD TOWN BAR": 975,
    # Financial District noodle shop (164 Pearl Street); Stewed Pork
    # Burger, confirmed via allmenus.com. Confirmed single location --
    # some delivery platforms list the same address under "Jenny's
    # Noodle Shop (Formerly Old Xi'an)," the same business rebranded,
    # not a second location.
    "OLD XI'AN": 595,
    # Grand Central-area bakery/cafe (120 East 42nd Street); a Blueberry
    # Muffin, confirmed via aggregated menu pricing. Confirmed single
    # location.
    "OLIVIO": 450,
    # Garment District restaurant (575 8th Avenue); One Egg on a Roll,
    # confirmed via the restaurant's own site. Confirmed single
    # location.
    "OLIYO": 350,
    # Flatiron/Koreatown restaurant (11 East 30th Street); Naengmyeon,
    # confirmed via press coverage. Confirmed single location.
    "OLLE": 1895,
    # East Harlem taqueria (339 East 108th Street); a Classic Taco,
    # confirmed via menupages.com. Confirmed single location.
    "OLLIN": 550,
    # Deli (761 Avenue of the Americas); a 2 Eggs Sandwich, confirmed
    # via aggregated menu pricing. Confirmed single location.
    "OLYMPIA DELI & JUICE": 495,
    # Flatiron/NoMad juice bar (62 Madison Avenue); Energy Balls,
    # confirmed via allmenus.com. Confirmed single location.
    "OM JUICE BAR": 300,
    # Upper East Side Indian restaurant (1531 York Avenue); a Samosa,
    # confirmed via aggregated menu listings. Confirmed single location.
    "OM RESTAURANT": 795,
    # Kips Bay omakase counter (157 East 33rd Street); the lunch
    # omakase, confirmed via restaurant press coverage. Confirmed
    # single location.
    "OMAKASE 33": 4800,
    # Hell's Kitchen omakase counter (400 West 50th Street); the
    # 15-course omakase, confirmed via theinfatuation.com. Confirmed
    # single location.
    "OMAKASE BY KORAMI": 8900,
    # East Village omakase counter (106 Avenue B); the 14-course
    # omakase, confirmed via evgrieve.com/Resy. Confirmed single
    # location.
    "OMAKASE BY TENTO": 7500,
    # Midtown East omakase counter (373 Madison Avenue); the 10-course
    # lunch omakase, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "OMAKASE OSUKAA": 4800,
    # West Village omakase counter (321 Bleecker Street); the 12-course
    # omakase, confirmed via aggregated menu listings. Confirmed single
    # location.
    "OMAKASE ROOM BY MAASER": 9500,
    # Lower East Side omakase counter (114 Eldridge Street); the
    # 13-course omakase, confirmed via Resy/aggregated menu listings.
    # Confirmed single location.
    "OMAKASE SUSHI BY NONAME": 8900,
    # Lower East Side Caribbean restaurant and rum bar (29A Clinton
    # Street); Chicken and Waffles, confirmed via aggregated menu
    # listings. Confirmed single location.
    "OMAR'S KITCHEN": 1400,
    # SoHo Kyoto-style Japanese restaurant (113 Thompson Street); the
    # Omen udon noodle dish, confirmed via the restaurant's own current
    # menu PDF. Confirmed single Manhattan location of a real
    # multi-city chain -- Omen has three locations in Kyoto, Japan, but
    # this is its only outpost outside Japan, the same "single
    # Manhattan row" edge case as Musaafer/NADC Burger/Nana's Green
    # Tea/NeueHouse/Nikko/Niku X/No Fork.
    "OMEN AZEN": 2150,
    # Greenwich Village Middle Eastern restaurant (131 7th Avenue
    # South); Shawarma Mini Pita, confirmed via aggregated menu
    # listings. Confirmed single location.
    "OMG SHAWARMA": 1000,
    # Koreatown restaurant (312 5th Avenue, Korean hot-springs cuisine);
    # Crispy Beef Fritters, confirmed via Toast/aggregated menu
    # listings. Confirmed single location.
    "ONCHEON": 1800,
    # East Village bar (12 1st Avenue); Caesar Salad, confirmed via
    # allmenus.com. Confirmed single location.
    "ONE AND ONE": 1200,
    # Upper West Side omakase counter (411B Amsterdam Avenue); the
    # 9-course lunch omakase, confirmed via the restaurant's own menu.
    # Confirmed single location.
    "ONE BITE OMAKASE": 4900,
    # Lower East Side bubble tea shop (124A Hester Street); Crispy
    # Chicken, confirmed via aggregated menu listings. Confirmed single
    # location.
    "ONE CUP TEA": 599,
    # Historic West Village fine-dining restaurant (17 Barrow Street,
    # since 1976); Duck Confit from the bar-only a la carte menu,
    # confirmed via allmenus.com. Confirmed single location.
    "ONE IF BY LAND, TWO IF BY SEA": 6000,
    # Lower East Side Thai restaurant (6 Clinton Street); the lunch
    # special, confirmed via beyondmenu.com. Confirmed single location.
    "ONE MORE THAI": 799,
    # Murray Hill Thai restaurant (153 East 33rd Street); the lunch
    # special, confirmed via allmenus.com. Confirmed single location.
    "ONE TWO THAI": 1399,
    # Financial District rooftop restaurant (140 Washington Street,
    # atop Club Quarters Hotel); Trio of Crostini, confirmed via
    # ediblemanhattan.com. Public-access restaurant (open walk-in via
    # Resy), treated as single-location per project convention for
    # single-address hotel restaurants. Confirmed single location.
    "ONE40": 1700,
    # Gramercy onigiri/handroll shop (171 3rd Avenue); Spicy Tuna Mayo
    # onigiri, confirmed via UberEats/DoorDash aggregate menu. Confirmed
    # single location.
    "ONIGIRI TANAKAYA": 599,
    # Chelsea Japanese grab-and-go shop (547 Avenue of the Americas);
    # Spicy Tuna Onigiri, confirmed via the shop's own site. Confirmed
    # single location.
    "ONIMART": 649,
    # Garment District Szechuan/Cantonese restaurant (128 West 36th
    # Street); the lunch special, confirmed via the restaurant's own
    # site (oohunyc.com). Confirmed single location -- some aggregators
    # show it as closed, but DOHMH's active status is trusted as the
    # source of truth, the same call as Ippudo NY and Nangman BBQ.
    "OOHU SZECHUAN & CANTON CUISINES": 1299,
    # Upper East Side sushi restaurant (1575 3rd Avenue); California
    # Roll, confirmed via aggregated menu listings. Confirmed single
    # location.
    "OOKI SUSHI": 800,
    # Midtown East rooftop lounge (3 Mitchell Place, Beekman Tower,
    # 26th floor); Steak Tartare from the bar-food menu, confirmed via
    # biteofthebest.com. Confirmed single location.
    "OPHELIA": 2400,
    # East Village pizzeria (176 2nd Avenue, James Beard-nominated);
    # the Classic pizza, confirmed via the restaurant's own current
    # menu (via Doordash aggregate). Confirmed single location.
    "OPS": 1600,
    # Flatiron Mediterranean restaurant (35 West 20th Street, former
    # Periyali space); Taramosalata, confirmed via aggregated menu
    # listings. Confirmed single location.
    "OPTO": 2106,
    # SoHo Levantine restaurant (450 West Broadway); Golden Halloumi
    # Kadayif, confirmed via the restaurant's own menu (oresh.com).
    # Confirmed single location.
    "OR'ESH": 995,
    # Midtown East speakeasy-style whiskey bar (212 East 52nd Street,
    # "Bar Orai"); Truffle Tots, confirmed via aggregated menu listings.
    # Confirmed single location.
    "ORAI RECORD BAR": 1200,
    # Greenwich Village Japanese ramen restaurant (579 Avenue of the
    # Americas); Shoyu Ramen, confirmed via aggregated menu listings.
    # Confirmed single location.
    "ORAMEN": 2100,
    # Midtown East Italian cafe/bakery (1045 1st Avenue); Blueberry
    # Financier, confirmed via Uber Eats aggregate menu. Confirmed
    # single location.
    "ORANGE MOON CAFE": 625,
    # Lower East Side vegan deli (78 Orchard Street); the Bowery
    # Sandwich, confirmed via the restaurant's own site. Confirmed
    # single location.
    "ORCHARD GROCER": 1399,
    # Nolita live-fire American restaurant (174 Mott Street); Grilled
    # Bread or Grilled Carrots (tied cheapest confirmed item), confirmed
    # via theinfatuation.com. Confirmed single location.
    "ORIANA": 1400,
    # West Village cocktail bar (325 West 11th Street, "Orient Express
    # Cocktail Bar"); Hummus, confirmed via allmenus.com. Confirmed
    # single location.
    "ORIENT EXPRESS": 700,
    # Washington Heights Chinese takeout counter (3774 Broadway); Roast
    # Pork Egg Roll, confirmed via the restaurant's own aggregate menu.
    # Confirmed single location.
    "ORIENTAL CHINESE FOOD TAKEOUT": 275,
    # East Harlem Chinese restaurant (1728 Madison Avenue); Fried
    # Chicken Wings (4), confirmed via allmenus.com. Confirmed single
    # location.
    "ORIENTAL PALACE": 850,
    # Yorkville pizzeria (1562 3rd Avenue); a basic cheese slice,
    # confirmed via Slice.com. Confirmed single location.
    "ORIGINAL ROMA PIZZA": 350,
    # Gramercy diner (395 2nd Avenue); Char-Broiled Beef Burger,
    # confirmed via beyondmenu.com. Confirmed single location.
    "ORION DINER & GRILL": 1275,
    # West Village cafe/wine bar (668 Greenwich Street); a plain
    # croissant, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "OROVA": 600,
    # Times Square Japanese restaurant (654 9th Avenue, "Osaka Fusion
    # BBQ & Sushi"); Shrimp Avocado Roll, confirmed via the restaurant's
    # own site. Confirmed single location -- a differently-named,
    # unrelated kosher restaurant "Osaka Sushi NYC" at 1165 2nd Avenue
    # is priced separately below.
    "OSAKA FUSION SUSHI & BBQ": 1200,
    # Upper East Side kosher sushi restaurant (1165 2nd Avenue, "Osaka
    # Sushi NYC"); Tuna Avocado Roll, confirmed via the restaurant's own
    # menu. Confirmed single location -- unrelated to the differently
    # named, differently owned "Osaka Fusion BBQ & Sushi" above.
    "OSAKA SUSHI NYC": 900,
    # Koreatown Korean gastropub (5 West 31st Street); Korean Market
    # Fried Chicken, confirmed via aggregated delivery-platform
    # listings. Confirmed single location -- the name derives from the
    # address (5-31). A duplicate DOHMH registration exists for the
    # second-floor cocktail bar inside the same restaurant ("Osamil
    # Upstairs"), accessed via the same entrance; skipped as the same
    # business, not priced separately.
    "OSAMIL": 3900,
    # NoMad Victorian-themed bar and restaurant (45 West 27th Street);
    # Buffalo Cauliflower, Wilde Wings, Chicken Dumplings, or Crispy
    # Calamari (all tied cheapest at $19), confirmed via aggregated
    # menu listings. Confirmed single location.
    "OSCAR WILDE'S": 1900,
    # West Village restaurant (466 Hudson Street); French Onion Soup,
    # confirmed via aggregated menu listings. Confirmed single
    # location.
    "OSCAR'S PLACE": 900,
    # Upper West Side Italian restaurant (53 West 106th Street);
    # Ravioli Di Zucca, confirmed via menupages.com. Confirmed single
    # location.
    "OSTERIA 106": 2000,
    # Greenwich Village Italian restaurant (57 West 10th Street);
    # Insalata, confirmed via aggregated menu listings. Confirmed
    # single location.
    "OSTERIA 57": 2100,
    # Upper West Side Italian restaurant (646 Amsterdam Avenue); Kale &
    # Romaine Caesar salad, confirmed via aggregated menu listings.
    # Confirmed single location.
    "OSTERIA ACCADEMIA": 1500,
    # Times Square Italian restaurant (142 West 44th Street); Bruschetta
    # al Pomodoro, confirmed via aggregated menu listings. Confirmed
    # single location.
    "OSTERIA AL DOGE": 1600,
    # Morningside Heights cafe (2882 Broadway, near Columbia
    # University); Iced Coffee, confirmed via aggregated menu listings.
    # Confirmed single Manhattan location of a real multi-borough
    # chain -- its only other active location ("AvaBrew by Oren's") is
    # in Brooklyn, outside Manhattan, the same "single Manhattan row"
    # edge case as Omen Azen/Musaafer/NADC Burger/Nana's Green
    # Tea/NeueHouse/Nikko/Niku X/No Fork; several other former
    # Manhattan locations (Grand Central Market, 3rd Avenue, Waverly
    # Place) are confirmed closed.
    "OREN'S DAILY ROAST": 325,
    # Little Italy Italian restaurant (133 Mulberry Street); OB Fried
    # Calamari, confirmed via the restaurant's own delivery-platform
    # ordering pages (DoorDash/Uber Eats). Confirmed single location.
    "OSTERIA BAROCCA": 2000,
    # Seaport-area Italian restaurant & bar (212 Front Street); Snow
    # Pea Salad, confirmed via aggregated menu listings. Confirmed
    # single location.
    "OSTERIA DEL PORTO": 1500,
    # Greenwich Village Italian restaurant (15 East 12th Street);
    # Mozzarella In Carrozza, confirmed via aggregated menu listings
    # (skipped the menu's cheaper "EL"-prefixed items -- a prix-fixe
    # lunch-menu abbreviation, not a clearly standalone a la carte
    # price). Confirmed single location.
    "OSTERIA FIGA": 1700,
    # Midtown Italian restaurant/cafe (129 West 52nd Street); Create
    # Your Own Omelet, confirmed via aggregated menu listings.
    # Confirmed single location.
    "OSTERIA LA BAIA": 1200,
    # Midtown East Italian restaurant (209 East 42nd Street);
    # Minestrone, confirmed via aggregated menu listings. Confirmed
    # single location.
    "OSTERIA LAGUNA": 1600,
    # Upper East Side restaurant (1589 2nd Avenue, operating under this
    # DOHMH name though some listings still carry its prior "Bistro
    # Nando" branding); Burrata appetizer, confirmed via the
    # restaurant's own current menu. Confirmed single location.
    "OSTERIA NANDO": 1700,
    # West Village Italian restaurant (637 Hudson Street); Arancine
    # (rice balls), confirmed via aggregated menu listings. Confirmed
    # single location.
    "OSTERIA NONNINO": 1600,
    # Financial District Japanese restaurant (59 Nassau Street); Miso
    # Soup, confirmed via the restaurant's own delivery-platform
    # ordering pages. Confirmed single location.
    "OTANI": 400,
    # Union Square cafe (816 Broadway); Avo Smash Toast, confirmed via
    # aggregated menu listings. Confirmed single location.
    "OUTRO": 1500,
    # Midtown East sports bar & kitchen (225 East 44th Street); Turkey
    # Burger, confirmed via aggregated menu listings. Confirmed single
    # location.
    "OVERLOOK": 1349,
    # Chelsea pizzeria/enoteca (513 West 27th Street), part of the
    # Luzzo's restaurant group but with no second Ovest Pizzoteca
    # location found; Caesar Salad, confirmed via aggregated menu
    # listings. Confirmed single location.
    "OVEST PIZZOTECA": 1600,
    # Hudson Yards Mexican restaurant (501 West 30th Street), one of
    # chef Jose Andres's ThinkFoodGroup restaurants -- its only
    # Manhattan location, the same "single Manhattan row of a
    # multi-city chain" edge case as Nobu/Mastro's Steakhouse; single
    # taco, confirmed via the restaurant's own current menu.
    "OYAMEL": 700,
    # Upper East Side takeout sushi spot (230 East 80th Street);
    # avocado roll, confirmed via the restaurant's own delivery-
    # platform ordering pages. Confirmed single location.
    "OYISHI SUSHI": 600,
    # Upper West Side Asian fusion restaurant (760 Amsterdam Avenue,
    # a rebrand of the same address's former "LA New Ozen Asian," not
    # a second location); egg roll, confirmed via aggregated menu
    # listings. Confirmed single location.
    "OZEN": 150,
    # Hamilton Heights pizzeria (1747 Amsterdam Avenue); regular cheese
    # slice, confirmed via aggregated menu listings. Confirmed single
    # location.
    "P & M CLASSIC PIZZA & RESTAURANT": 275,
    # Midtown West Irish pub (837 7th Avenue; DOHMH registers the name
    # with mixed-case "Mc", matched exactly as stored); Onion Rings,
    # confirmed via aggregated menu-price listings. Confirmed single
    # location.
    "P.McDAID'S IRISH PUB": 1000,
    # East Harlem bakery/cafe (135 East 110th Street); a simple coffee,
    # confirmed via the bakery's own current ordering page. Confirmed
    # single location.
    "PABADE BAKERY & CAFE": 200,
    # Midtown East sushi/Asian restaurant (308 East 49th Street); an egg
    # roll, confirmed via aggregated delivery-platform menu listings.
    # Confirmed single location.
    "PACRIM": 200,
    # Chelsea Thai restaurant (114 8th Avenue); Bean Curd Soup, confirmed
    # via aggregated menu listings. Confirmed single location.
    "PAD THAI NOODLE LOUNGE": 600,
    # Little Italy Italian restaurant (136 Mulberry Street, publicly
    # branded "Paesano's of Mulberry Street"); Side Order of Meatballs
    # or Sausage, confirmed via aggregated menu listings. Confirmed
    # single location.
    "PAESANO'S": 395,
    # Washington Heights Dominican restaurant (501 West 167th Street);
    # Jugo Natural, confirmed via the restaurant's own delivery-platform
    # ordering pages. Confirmed single location.
    "PAISA PICAPOLLO": 600,
    # Tribeca upscale Indian restaurant (429 Greenwich Street); Plain
    # Naan, confirmed via aggregated menu listings -- overall a
    # $50-100/person menu, cheapest confirmed item used per this
    # project's budget-first convention.
    "PAISLEY": 400,
    # Union Square Colombian arepa/empanada stall (20 Union Square
    # West); a single empanada, confirmed via the vendor's own current
    # menu. Confirmed single location.
    "PALENQUE AREPAS & EMPANADAS": 625,
    # Washington Heights paleteria (121 Nagle Avenue; "La Michoacana" is
    # a common generic name shared by many unrelated independent
    # paleterias, but this specific "La Michoacanita" storefront reads
    # as its own single business); a water-based paleta, confirmed via
    # aggregated delivery-platform menu listings. Confirmed single
    # location.
    "PALETERIA LA MICHOACANITA": 250,
    # Midtown East steakhouse (89 East 42nd Street, inside Grand
    # Central; also has a Dallas, TX location under the same name and
    # menu -- the same "single Manhattan row of a multi-city chain"
    # edge case as Nobu/Mastro's Steakhouse); Baked Clams, confirmed via
    # aggregated menu listings.
    "PALLADINO'S": 2500,
    # The Plaza Hotel's famous tearoom (768 Fifth Avenue); the Plaza Tea
    # Selection (a la carte, not one of the $120-265 formal afternoon
    # tea packages), confirmed via aggregated menu listings. Confirmed
    # single location.
    "PALM COURT": 900,
    # Theater District location of "The Palm" steakhouse chain (250 West
    # 50th Street, the chain's sole currently-operating NYC location
    # per the chain's own site -- the same "single Manhattan row of a
    # multi-city chain" edge case as Nobu/Mastro's Steakhouse); Baked
    # Clams Casino or Oreganata, confirmed via aggregated menu listings.
    "PALM RESTAURANT": 1450,
    # Financial District Asian fusion restaurant/cocktail bar (41 John
    # Street); Hot & Sour Soup, confirmed via aggregated menu listings.
    # Confirmed single location.
    "PALM STREET": 800,
    # Chelsea Italian gelato/cafe (461 6th Avenue); an espresso,
    # confirmed via the shop's own current ordering page. Confirmed
    # single location.
    "PAMINA DOLCI E GELATO": 300,
    # Midtown Italian bakery/cafe (6 East 42nd Street); a pistachio
    # cream croissant, confirmed via aggregated menu-price listings.
    # Confirmed single location.
    "PAN D'ORO": 750,
    # Upper West Side Mexican restaurant (964 Amsterdam Avenue); a
    # single taco, confirmed via aggregated menu-price listings.
    # Confirmed single location.
    "PANCHO'S ANTOJITOS MEXICANOS": 300,
    # Harlem hip-hop-themed Chinese fusion restaurant/lounge (2331 12th
    # Avenue); Vegetable Fried Rice, corroborated across aggregated
    # delivery-platform menu listings. Confirmed single location.
    "PANDA HARLEM": 1400,
    # Inwood Chinese takeout restaurant (82B Nagle Avenue); a single egg
    # roll, confirmed via aggregated menu-price listings. Confirmed
    # single location.
    "PANDA HOUSE": 130,
    # East Village restaurant/cabaret dinner theater (178 2nd Avenue);
    # Hummus and Pita, confirmed via aggregated menu listings. Confirmed
    # single location.
    "PANGEA": 700,
    # East Village sandwich/panini counter (589 1st Avenue); a small
    # order of Cheese Fries, confirmed via the shop's own current menu.
    # Confirmed single location.
    "PANINI NATURAL FOODS": 475,
    # East Village Indian restaurant (93 1st Avenue, part of the East
    # 6th Street "Indian Row" cluster); a Papadum, confirmed via
    # aggregated menu listings. Confirmed single location.
    "PANNA II GARDEN INDIAN RESTAURANT": 295,
    # Greenwich Village Asian-bread bakery by chef Dominique Ansel (64
    # University Place, a distinct DOHMH name/concept from the
    # already-priced "DOMINIQUE ANSEL BAKERY"); a Mochi Toastie,
    # confirmed via aggregated menu listings. Confirmed single location.
    "PAPA D'AMOUR": 375,
    # Hudson Yards/Hell's Kitchen Japanese-Peruvian (Nikkei) restaurant
    # (501 West 34th Street); Side Pickled Cucumbers, confirmed via the
    # restaurant's own current menu -- overall a $20-30/dish menu,
    # cheapest confirmed item used per this project's budget-first
    # convention.
    "PAPA SAN": 750,
    # UES hot dog stand (206 East 86th Street, DOHMH registers the
    # business simply as "Papaya" though it operates publicly as the
    # historic "Papaya King," reopened 2024 half a block from its
    # original address; confirmed down to this single current NYC
    # location per the brand's own location count); a Classic hot dog,
    # confirmed via aggregated menu listings.
    "PAPAYA": 699,
    # Chinatown coffee shop (10 Mott Street); a "Pork" Puff (vegetarian),
    # confirmed via the shop's own current menu. Confirmed single
    # location.
    "PAPER SONS CAFE": 300,
    # Garment District pizzeria/Italian restaurant (485 7th Avenue);
    # Garlic Knots (5 pieces), confirmed via aggregated menu listings.
    # Confirmed single location.
    "PAPI PASTA & PIZZA": 472,
    # East Village Mexican restaurant (143 1st Avenue, DOHMH registers
    # the business as "Paq's Take Out" though it operates publicly as
    # "Paquito's"); a Quesadilla, confirmed via aggregated menu
    # listings. Confirmed single location.
    "PAQ'S TAKE OUT": 850,
    # West Village tea house (242 West 10th Street, distinct business
    # from the unrelated "Paq's Take Out"/"Paquito's" above despite the
    # similar name); a BLT tea sandwich, confirmed via aggregated menu
    # listings. Confirmed single location.
    "PAQUITA": 1100,
    # Hell's Kitchen Mexican restaurant (526 West 47th Street); Super
    # Nachos, confirmed via aggregated menu listings. Confirmed single
    # location.
    "PARADA 47 MEXICAN RESTAURANT": 800,
    # Lower East Side French restaurant & bar (162 Orchard Street);
    # Marinated Olives or Mixed Nuts (same price), confirmed via
    # aggregated delivery-platform menu listings -- overall a $30-40+
    # entree menu, cheapest confirmed item used per this project's
    # budget-first convention.
    "PARDON ME": 1050,
    # East Village French restaurant, publicly branded "PMF - Pardon My
    # French" (103 Avenue B); a dessert (Banana Split, Tartelette au
    # Chocolat, or Poire Belle Helene, all same price), confirmed via
    # aggregated menu listings -- overall a $20-50/person menu, cheapest
    # confirmed item used per this project's budget-first convention.
    "PARDON MY FRENCH": 700,
    # Midtown French brasserie inside the Le Meridien hotel (120 West
    # 57th Street); a breakfast pastry, confirmed via the restaurant's
    # own current breakfast menu -- overall a $31-50/person dinner menu,
    # cheapest confirmed item used per this project's budget-first
    # convention.
    "PARIS BAR": 700,
    # Little Italy/Nolita Italian bakery and deli (198 Mott Street,
    # since 1903, cash only); an Italian Hero sandwich, confirmed via
    # aggregated menu listings. Confirmed single location.
    "PARISI BAKERY & DELI": 1250,
    # Little Italy Korean specialty coffee shop (119 Elizabeth Street);
    # an iced oat latte, confirmed via aggregated secondhand listings.
    # Confirmed single location.
    "PARK AT KIMS": 550,
    # Murray Hill American tavern (99 Park Avenue); French Onion Soup,
    # confirmed via aggregated menu listings -- overall a $30-and-under
    # menu, cheapest confirmed item used per this project's budget-first
    # convention.
    "PARK AVENUE TAVERN": 1400,
    # Midtown East New American brasserie/cafe by chef David Burke (277
    # Park Avenue, ground floor with its own public entrance -- distinct
    # from the separate tenant-only "277 Park Avenue Cafe'"/"Park Ave
    # Juice Co" amenity-center businesses at the same address, which are
    # not open to the public); Two Simply Scrambled Eggs, confirmed via
    # the restaurant's own current cafe menu.
    "PARK AVE KITCHEN BY DAVID BURKE": 600,
    # Garment District New American restaurant inside the Refinery
    # Hotel (63 West 38th Street, confirmed the hotel's own address
    # despite listings also referencing the attached 64 West 39th
    # Street side of the same building); a Malted Waffle, confirmed
    # via the restaurant's own current breakfast menu -- overall a
    # $30-and-under menu, cheapest confirmed item used per this
    # project's budget-first convention.
    "PARKER & QUINN": 1800,
    # Upper West Side pizza place and cocktail bar (320 Columbus
    # Avenue, corner of 75th Street); a Burrata appetizer, confirmed
    # via aggregated menu listings -- overall a $19-29 pizza menu,
    # cheapest confirmed item used per this project's budget-first
    # convention.
    "PARLA": 1100,
    # Hamilton Heights/Sugar Hill hookah lounge and cafe (1780
    # Amsterdam Avenue); a baklava, confirmed via aggregated menu
    # listings as the only food item on an otherwise drinks-only
    # menu. Confirmed single location.
    "PARLAY CAFE": 250,
    # NoMad Italian-American restaurant and downstairs bar sharing one
    # DOHMH address (444 Park Avenue South, inside Hotel Park Ave);
    # a Green Salad / Fruit Salad, confirmed via the restaurant's own
    # current menu -- overall a $12-and-up lunch/dinner menu, cheapest
    # confirmed item used per this project's budget-first convention.
    "PARK ROSE / SEED LIBRARY": 1000,
    # Sutton Place/Midtown East Irish pub (350 East 53rd Street);
    # Soup of the Day, confirmed via aggregated menu listings --
    # overall a $20-40 pub menu, cheapest confirmed item used per this
    # project's budget-first convention. Confirmed single location,
    # no second Parnell's found.
    "PARNELL'S PUB": 900,
    # Union Square Taiwanese night-market-themed arcade and bubble tea
    # cafe (220 East 14th Street); OG Fries, confirmed via aggregated
    # menu listings as the clearest single-item price on a menu where
    # the bubble tea itself is mostly sold as a "2 for" bundle price.
    # A differently-addressed "Partea Lab" tea bar inside a separate
    # sushi-omakase restaurant group (32 East 32nd Street) was checked
    # and confirmed to be an unrelated business, not a second location
    # of this one.
    "PARTEA": 700,
    # Lower East Side artisan bakery (31 Essex Street); a croissant,
    # confirmed via aggregated menu listings. Confirmed single
    # location.
    "PARTYBUS BAKESHOP": 400,
    # Upper East Side contemporary French restaurant (1308 Madison
    # Avenue); Daily Soup, confirmed via aggregated menu listings --
    # overall a $30-and-under menu, cheapest confirmed item used per
    # this project's budget-first convention.
    "PASCALOU": 1000,
    # Flatiron/Gramercy Indian bistro (36 East 20th Street); Jackfruit
    # Ghee Roast, a priced a la carte dish, used in preference to the
    # restaurant's $140-155 tasting menus per this project's
    # budget-first convention.
    "PASSERINE": 3000,
    # Lower East Side build-your-own-pasta counter (199 Orchard
    # Street); the Make Your Own Pasta base, confirmed via the
    # restaurant's own current menu as its most-ordered item.
    # Confirmed single location.
    "PASTA LAB": 1200,
    # Midtown West Italian trattoria (142 West 49th Street); Stuffed
    # Mushrooms, confirmed via aggregated menu listings -- overall a
    # $30-and-under menu, cheapest confirmed item used per this
    # project's budget-first convention.
    "PASTA LOVERS TRATTORIA": 1500,
    # East Village build-your-own pasta counter (441 East 9th Street);
    # the base Fettuccine Alfredo / Gnocchi Alfredo, confirmed via the
    # restaurant's own current menu as its lowest-priced base option
    # before add-on sauces/toppings.
    "PASTA RULLO": 990,
    # Chelsea Sicilian restaurant and wine bar (186 9th Avenue); fried
    # breaded Castelvetrano olives stuffed with pecorino, confirmed via
    # aggregated menu listings -- overall a $20-30/person menu,
    # cheapest confirmed item used per this project's budget-first
    # convention.
    "PASTAI": 1200,
    # Chinatown Vietnamese restaurant (85 Baxter Street); Summer Rolls
    # (2 pieces), confirmed via aggregated menu listings -- overall a
    # $10-20/person menu, cheapest confirmed item used per this
    # project's budget-first convention.
    "PASTEUR GRILL & NOODLES": 1100,
    # West Village Italian pastry shop, family-owned since 1974 (243
    # Bleecker Street); a cannoli, confirmed via aggregated menu
    # listings. Confirmed single location, distinct from the
    # unrelated "La Bella Ferrara Pasticceria" (Little Italy, a
    # different bakery under a different name).
    "PASTICCERIA ROCCO": 500,
    # Harlem build-your-own-pasta spot (264 Lenox Avenue); Burro E
    # Parmigiano Pasta, confirmed via aggregated menu listings as its
    # lowest-priced pasta. Confirmed single location.
    "PASTITALIA": 1540,
    # Lower East Side Venezuelan restaurant (139 Essex Street, serving
    # since 2005); Maduros with Cheese + Nata, confirmed via
    # aggregated menu listings. Confirmed single location.
    "PATACON PISAO": 875,
    # Inwood Latin American bar and grill (251 Dyckman Street); a
    # Flan, confirmed via aggregated menu listings -- overall a
    # $20-50/person menu, cheapest confirmed item used per this
    # project's budget-first convention.
    "PATE PALO": 800,
    # Upper East Side French patisserie (1340 Lexington Avenue); a
    # Madeleine, confirmed via the bakery's own ordering site.
    # Confirmed single location.
    "PATISSERIE VANESSA": 325,
    # Hamilton Heights/West Harlem Caribbean restaurant (1627
    # Amsterdam Avenue); a side (House Salad/Garlic Mashed Banana, both
    # tied for cheapest), confirmed via press coverage and aggregated
    # menu listings. Confirmed single location.
    "PATRICK'S ON THE HILL": 900,
    # Hell's Kitchen Mexican restaurant (608 9th Avenue); a Soft Veggie
    # Taco, confirmed via aggregated menu listings. No second Patron
    # Mexican Grill location found anywhere in NYC. Confirmed single
    # location.
    "PATRON MEXICAN GRILL": 1300,
    # Times Square-area restaurant/bar (242 West 49th Street); a side
    # (Mac & Cheese/Collard Greens/Roasted Vegetables/Fries, all tied),
    # confirmed via the restaurant's own ordering site. Confirmed
    # single location.
    "PATTIN'": 1200,
    # Theatre District pizza counter (231 West 46th Street), known for
    # grandma slices; a plain cheese slice, confirmed via the
    # restaurant's own ordering site. Confirmed single location.
    "PATZERIA'S PERFECT PIZZA": 375,
    # East Village 1950s-style burger diner (131 2nd Avenue); a
    # Cheeseburger, confirmed via the restaurant's own ordering site.
    # Confirmed single location.
    "PAUL'S DA BURGER JOINT": 1060,
    # Times Square Contemporary Italian restaurant inside the Hilton
    # Garden Inn (136 West 42nd Street), independently branded and
    # open to walk-in non-guests; a Butternut Squash Soup, confirmed
    # via aggregated menu listings -- the restaurant's own branding is
    # unique to this address, same convention as NY Edition
    # Hotel/The Clocktower. Confirmed single location.
    "PAUL'S ON TIMES SQUARE (HILTON GARDEN INN)": 1200,
    # Lower East Side Italian restaurant (251 Broome Street); a Dolce
    # Ricotta, confirmed via aggregated menu listings (the regular
    # menu's cheapest item -- happy-hour-only specials excluded per
    # this project's convention). Confirmed single location.
    "PAUSA": 1495,
    # Midtown French bakery-cafe from chefs ex-Balthazar/Jungsik/Per
    # Se/Jungsik (20 West 46th Street); a Jambon Beurre, confirmed via
    # the bakery's own ordering site. Confirmed single location.
    "PAVE NYC": 900,
    # East Village mochi and coffee shop (199 Avenue B); a Tiramisu
    # Mochi, confirmed via the shop's own ordering site. Confirmed
    # single location.
    "PAVLO MOCHI": 475,
    # Midtown Italian restaurant (1375 6th Avenue); a Crab Stuffed
    # Shrimp, confirmed via aggregated menu listings. Confirmed single
    # location.
    "PAZZA NOTTE": 1500,
    # Harlem steakhouse (60 West 125th Street); an Asparagus appetizer,
    # confirmed via the restaurant's own ordering site -- overall a
    # $50-100/person menu, cheapest confirmed item used per this
    # project's budget-first convention. Confirmed single location.
    "PB BRASSERIE": 2000,
    # Hudson Yards fine-dining restaurant (30 Hudson Yards, DOHMH
    # address 500 West 33rd Street -- same Hudson Yards complex); a
    # raw-bar Oyster, confirmed via aggregated menu listings -- overall
    # a $100+/person menu, cheapest confirmed item used per this
    # project's budget-first convention. Confirmed single location.
    "PEAK WITH PRICELESS": 2900,
    # Financial District classic diner (212 Pearl Street); Two Eggs
    # Any Style, confirmed via aggregated menu listings. Confirmed
    # single location.
    "PEARL DINER": 825,
    # Nolita upscale Italian restaurant (194 Elizabeth Street); a
    # Margherita Pizza, confirmed via aggregated menu listings --
    # overall a $50+/person menu, cheapest confirmed item used per this
    # project's budget-first convention. Confirmed single location.
    "PEASANT": 1100,
    # Chinatown/Lower East Side fried-chicken spot (83 Henry Street); a
    # Whole Wings (4) order, confirmed via aggregated menu listings. A
    # second location (244 Flatbush Ave, Brooklyn) has since closed per
    # Yelp, leaving this the only active location. Confirmed single
    # location.
    "PECKING HOUSE": 1599,
    # Greenwich Village pub (145 Bleecker Street); a Hamburger,
    # confirmed via aggregated menu listings. Confirmed single
    # location.
    "PECULIAR PUB": 1200,
    # Morningside Heights Chinese takeout counter (3163 Broadway); an
    # Egg Roll, confirmed via aggregated menu listings. Confirmed
    # single location.
    "PEKING GARDEN": 100,
    # Harlem Chinese takeout counter (2162 8th Avenue/Frederick
    # Douglass Blvd); a Shrimp Lo Mein, confirmed via aggregated menu
    # listings -- the "II" in the name reflects a second iteration by
    # the same local owner (corporate filing: "Peking Kitchen II of
    # 2008 Inc."), not a multi-location chain; other NYC restaurants
    # sharing the generic "Peking Kitchen" name (Bronx, Brooklyn,
    # Staten Island) show no ownership link, same generic-naming
    # pattern as this file's "New ___" Chinese-takeout cluster.
    # Confirmed single location.
    "PEKING KITCHEN II": 875,
    # Upper East Side ramen/noodle restaurant (1016 Lexington Avenue);
    # an Edamame side, confirmed via aggregated menu listings.
    # Confirmed single location.
    "PENG'S NOODLE FOLK": 975,
    # Chelsea New American restaurant (132 West 31st Street); an
    # Arancini/Ten Spiced Wings (both tied for cheapest food item),
    # confirmed via aggregated menu listings. Confirmed single
    # location.
    "PENNSYLVANIA 6": 1600,
    # East Village seafood wine bar (90 East 10th Street); a raw-bar
    # Oyster, confirmed via press coverage -- overall a $150-200/person
    # menu, cheapest confirmed item used per this project's
    # budget-first convention. Confirmed single location.
    "PENNY": 350,
    # Washington Heights bar (3898 Broadway); a Whiskey Brownie,
    # confirmed via aggregated menu listings. Confirmed single
    # location.
    "PENNY JO'S": 900,
    # Midtown East coffee shop (305 East 45th Street); a Seasonal
    # Coffee, confirmed via the shop's own ordering site. Confirmed
    # single location.
    "PENNYLANE COFFEE": 250,
    # Governors Island popsicle stand (Liggett Terrace, DOHMH address
    # 517 Clayton Road); a shave ice, confirmed via aggregated menu
    # listings -- genuinely public (no ferry fee, free island access).
    # Its original Brooklyn shop (opened 2008) predates this
    # Governors Island outpost, the same multi-city-but-single-
    # Manhattan-row edge case as Roberta's/Musaafer/etc. Confirmed
    # single Manhattan location.
    "PEOPLE'S POPS (Governor's Island)": 250,
    # Chelsea Italian restaurant (195 10th Avenue); a Tomato Bruschetta,
    # confirmed via aggregated menu listings. Confirmed single
    # location.
    "PEPE GIALLO": 1200,
    # Upper West Side pizza counter (21 West End Avenue); a Calzone,
    # confirmed via the restaurant's own ordering platform. Confirmed
    # single location.
    "PEPERINO": 900,
    # Tribeca Tuscan restaurant (281 West Broadway); a Terrina di Cozze
    # al Burro (steamed mussels), confirmed via aggregated menu
    # listings -- overall a $30+/person menu, cheapest confirmed item
    # used per this project's budget-first convention. Confirmed single
    # location.
    "PEPOLINO": 2000,
    # Garment District Szechuan restaurant (66 West 39th Street); Wood Ear
    # Salad or Cucumber Salad (tied cheapest appetizer), confirmed via
    # aggregated menu listings -- overall a mid-priced menu, cheapest
    # confirmed item used per this project's budget-first convention.
    # Confirmed single location.
    "PEPPERCORN STATION": 800,
    # East Harlem small-plates/cocktail bar (1693 Lexington Avenue); a
    # happy-hour wine, confirmed via the bar's own happy hour listing.
    # Confirmed single location.
    "PERCH BAR": 1200,
    # Upper West Side picnic caterer (405 Central Park West); a Baguettini
    # Sandwich, confirmed via the business's own ordering platform.
    # Confirmed single location.
    "PERFECT PICNIC": 650,
    # NoMad Mediterranean restaurant and lounge (36 West 28th Street); a
    # Mezze item (Tzatziki, Babaganoush, or Warm Olives, tied cheapest),
    # confirmed via the restaurant's own menu. Confirmed single location.
    "PERGOLA 36": 1200,
    # Inwood breakfast/brunch diner (158 Dyckman Street); a 2 Eggs Sandwich,
    # confirmed via aggregated menu listings. Confirmed single location.
    "Perista Cafe": 395,
    # Washington Heights Latin cocktail bar (3454 Broadway); a taco (the
    # bar's standing all-day Tuesday price), confirmed via aggregated menu
    # listings. Confirmed single location.
    "PERLA NEGRA COCTELERIA": 800,
    # West Village oyster and raw bar (22 Greenwich Avenue); a happy-hour
    # oyster, confirmed via the bar's own happy hour listing -- overall a
    # $18+/item menu, cheapest confirmed item used per this project's
    # budget-first convention. Confirmed single location.
    "PERLE": 200,
    # Upper East Side restaurant inside the Pierre Hotel (2 East 61st
    # Street); a Mushroom Bisque or Caesar Salad (tied cheapest starter),
    # confirmed via aggregated menu listings -- a public hotel restaurant,
    # not a guest-only amenity, consistent with this project's hotel-
    # restaurant convention. Confirmed single location.
    "PERRINE": 1600,
    # Midtown East bistro across from Grand Central (90 East 42nd Street,
    # not to be confused with the unrelated Pershing Square Capital
    # Management hedge fund at the same DOHMH-adjacent block); an Espresso,
    # confirmed via aggregated menu listings. Confirmed single location.
    "PERSHING SQUARE CAFE": 500,
    # Midtown East seafood kitchen (601 Lexington Avenue); a Fennel Avocado
    # Salad, confirmed via aggregated delivery-platform menu listings.
    # Confirmed single location.
    "PESCE LULU": 1650,
    # Lower East Side pie shop (61 Delancey Street); a 4oz ice cream cup
    # (cheapest menu item; pie is sold whole or by the $9+ slice),
    # confirmed via aggregated menu listings. Confirmed single location.
    "PETEE'S PIE COMPANY": 600,
    # Chelsea Irish-American pub, operating since 1936 (152 7th Avenue); a
    # Gelato, confirmed via the pub's own menu -- overall a $20-30/person
    # menu, cheapest confirmed item used per this project's budget-first
    # convention. Confirmed single location.
    "PETER MCMANUS CAFE": 495,
    # East Village French patisserie (229 1st Avenue); a macaron,
    # confirmed via aggregated menu listings. Confirmed single location.
    "PETIT CHOU": 375,
    # West Village address shared by two independently-run restaurants, a
    # French bistro (Petite Boucherie) and a sushi omakase counter below it
    # (Omakase Room by Mitsu), registered as one DOHMH business (14
    # Christopher Street); Petite Boucherie's Soupe a l'Oignon, confirmed
    # via aggregated menu listings -- the omakase counter runs $220/person,
    # cheapest confirmed item of the pair used per this project's budget-
    # first convention. Confirmed single location.
    "PETITE BOUCHERIE / OMAKASE ROOM BY MITSU": 1900,
    # Tribeca Italian restaurant (34 White Street); a Bruschetta, confirmed
    # via the restaurant's own menu -- overall a $31-50/person menu,
    # cheapest confirmed item used per this project's budget-first
    # convention. Confirmed single location.
    "PETRARCA": 900,
    # East Village tavern and grill, an East Village staple since 1968 (359
    # Bowery); a Bread Pudding Cake, confirmed via the restaurant's own
    # menu -- overall a $20-30/person menu, cheapest confirmed item used
    # per this project's budget-first convention. Confirmed single
    # location.
    "PHEBE'S": 900,
    # Yorkville Irish pub, open since 1957 (1682 1st Avenue); a classic hot
    # dog, confirmed via aggregated menu listings. Confirmed single
    # location.
    "PHIL HUGHES BAR": 300,
    # Little Italy/Bowery Vietnamese restaurant (157 Mott Street); a
    # Vietnamese spring roll, confirmed via the restaurant's own menu --
    # distinct, cash-only pricing structure unrelated to the "Pho 35"/
    # "Pho Maiden Lane" cluster below. Confirmed single location.
    "PHO BANG": 475,
    # Two Bridges Vietnamese restaurant (30 Market Street); Egg Rolls,
    # confirmed via aggregated delivery-platform menu listings -- a
    # distinct menu/pricing structure from the hidden-chain cluster below.
    # Confirmed single location.
    "PHO GA VANG": 1299,
    # Chinatown Vietnamese restaurant (277 Grand Street); a Shrimp Summer
    # Roll, confirmed via aggregated menu listings -- a distinct menu/
    # pricing structure from the hidden-chain cluster below. Confirmed
    # single location.
    "PHO GRAND": 765,
    # Upper West Side Vietnamese restaurant (141 West 72nd Street); a
    # Shrimp Summer Roll (2 pcs), confirmed via the restaurant's own menu
    # -- a distinct menu/pricing structure from the hidden-chain cluster
    # below. Confirmed single location.
    "PHO SHOP": 1200,
    # Chinatown/Bowery Cantonese restaurant (85 Bowery, sister restaurant
    # to Potluck Club); olive/breadsticks, confirmed via aggregated menu
    # listings -- overall a $31-50/person menu, cheapest confirmed item
    # used per this project's budget-first convention. Confirmed single
    # location.
    "PHOENIX PALACE": 800,
    # Murray Hill Vietnamese/Asian-fusion restaurant (165 East 33rd
    # Street); Crab Rangoon, confirmed via aggregated menu listings.
    # Confirmed single location.
    "PHOSHIME": 920,
    # East Village specialty tea shop (96 St Marks Place, opened 2011); a
    # Cinnamon Apple Spice tea, confirmed via the shop's own menu.
    # Confirmed single location.
    "PHYSICAL GRAFFITEA": 575,
    # Financial District Greek bakery-cafe (35 Cedar Street); a Tyropita
    # or Spanakopita (tied cheapest), confirmed via aggregated menu
    # listings. Confirmed single location.
    "PI GREEK BAKERIE": 850,
    # Nolita/Little Italy Italian restaurant, pizzeria, and wine bar (351
    # Broome Street); a Timballo di Zucchine, confirmed via aggregated
    # menu listings -- overall a $31-50/person menu, cheapest confirmed
    # item used per this project's budget-first convention. Confirmed
    # single location.
    "PIACERE": 2095,
    # Lower East Side bar/live-music venue, operating since 2002 (158
    # Ludlow Street); happy-hour fries, confirmed via the venue's own
    # happy hour listing -- overall a $7-10/item food menu, cheapest
    # confirmed item used per this project's budget-first convention.
    # Confirmed single location.
    "PIANOS": 300,
    # Harlem Mexican restaurant (3424 Broadway); a Tres Leches or Vanilla
    # Flan (tied cheapest dessert), confirmed via the restaurant's own
    # menu. Confirmed single location.
    "PICANTE": 800,
    # Upper West Side Mexican restaurant (768 Amsterdam Avenue); a
    # Guacamole, confirmed via aggregated menu listings -- overall a $30
    # and under menu, cheapest confirmed item used per this project's
    # budget-first convention. Confirmed single location.
    "PICO DE GALLO BAR & KITCHEN": 500,
    # East Village BYOB Italian restaurant (77 East 4th Street); an
    # Insalata Caprese, confirmed via aggregated menu listings. Confirmed
    # single location -- distinctly branded from the unrelated "Piccola
    # Cucina" restaurant group excluded below.
    "PICCOLA STRADA": 1000,
    # Soho Italian restaurant (40 Kenmare Street); a $9 martini (the
    # restaurant's own standing nightly special, cheaper than any food
    # item on its $20+/plate menu), confirmed via the restaurant's own
    # site. Confirmed single location.
    "PICCOLO MORINI": 900,
    # Roosevelt Island pizzeria/trattoria (455 Main Street, within
    # Manhattan's borough boundaries though geographically separate from
    # the island of Manhattan); Garlic Knots, confirmed via aggregated
    # menu listings. Confirmed single location.
    "PICCOLO TRATTORIA": 375,
    # Midtown East food-hall cheese counter inside Shaver Hall (424 5th
    # Avenue, the former Lord & Taylor building); bread, confirmed via a
    # press review of the counter's own pricing. Confirmed single
    # location.
    "PICK AND CHEESE, LAYAWAY BAR AND BODEGA": 350,
    # Seasonal fried-pickle kiosk at Bryant Park's Winter Village (42 West
    # 42nd Street); a 4-pickle order, confirmed via the vendor's own
    # pricing -- a walk-up public food vendor with confirmed pricing, the
    # same precedent as People's Pops (batch 95). Confirmed single
    # location.
    "PICKLE ME PETE": 300,
    # West Village gay bar, a Christopher Street fixture (8 Christopher
    # Street); a happy-hour drink, confirmed via the bar's own happy hour
    # listing. Confirmed single location.
    "PIECES": 300,
    # Chelsea seafood/Vietnamese-fusion restaurant (265 8th Avenue,
    # operating as "Pier 23 Nha"); Fried Calamari, confirmed via
    # aggregated menu listings. Confirmed single location.
    "PIER 23": 899,
    # Ridgewood/Queens-and-Brooklyn pierogi business's seasonal Bryant
    # Park Winter Village pop-up stand (42 West 42nd Street); a Potato &
    # Cheese Pierogi, confirmed via the business's own menu -- another
    # multi-city-but-single-Manhattan-row edge case, the same pattern as
    # People's Pops (batch 95): its home restaurants are in Brooklyn and
    # Queens, and this holiday-market stand is its only Manhattan
    # presence.
    "PIEROGI BOYS": 1350,
    # Union Square Mediterranean wine bar (53 Irving Place); a glass of
    # wine, confirmed via the bar's own menu -- overall a $30-and-under
    # menu, cheapest confirmed item used per this project's budget-first
    # convention. Confirmed single location.
    "PIERRE LOTI WINE BAR": 1000,
    # Nolita all-pink Italian restaurant and cocktail bar (174 Elizabeth
    # Street); Tiramisu, confirmed via aggregated menu listings --
    # overall a $30-40/person menu, cheapest confirmed item used per this
    # project's budget-first convention. Confirmed single location.
    "PIETRO NOLITA": 1500,
    # Lower East Side brunch spot (42 Avenue B); Parmesan Truffle Fries,
    # confirmed via the restaurant's own catering/menu listing. Confirmed
    # single location.
    "PIG & BUTTER": 800,
    # Upper West Side Filipino/Thai restaurant (433 Amsterdam Avenue); a
    # side of Jasmine Rice, confirmed via the restaurant's own menu --
    # overall a $16+/plate menu, cheapest confirmed item used per this
    # project's budget-first convention. Confirmed single location.
    "PIG & KHAO": 400,
    # Upper East Side/Yorkville Chinese restaurant (1420 3rd Avenue); a
    # soup, confirmed via aggregated menu listings. Confirmed single
    # location.
    "PIG HEAVEN": 325,
    # Upper East Side Spanish tapas restaurant, established 2010 (265
    # East 78th Street); a happy-hour beer, confirmed via the
    # restaurant's own happy hour listing -- overall a $30-50/person
    # dinner menu, cheapest confirmed item used per this project's
    # budget-first convention. Confirmed single location.
    "PIL PIL": 500,
    # Soho Chinese restaurant (177 Prince Street); Pork Soup Dumplings,
    # confirmed via the restaurant's own menu -- overall a $31-50/person
    # menu (a whole Peking Duck runs $115), cheapest confirmed item used
    # per this project's budget-first convention. Confirmed single
    # location.
    "PINCH CHINESE": 1800,
    # Chinatown seafood/dim sum restaurant (22 Mott Street, operating as
    # "Ping's Seafood"); a steamed dim sum item (Crab and Seafood
    # Dumpling, Seafood Spinach Dumpling, or Seafood Shumai, tied
    # cheapest), confirmed via aggregated menu listings. Confirmed single
    # location.
    "PING'S": 850,
    # Chinatown Japanese dessert shop (11 Mott Street); a single cheese
    # tart, confirmed via the shop's own ordering platform. Confirmed
    # single location.
    "PINKLADY CHEESE TART": 395,
    # Lower East Side art-forward restaurant and cocktail bar (171A
    # Chrystie Street); a happy-hour dollar oyster, confirmed via the
    # restaurant's own happy hour listing -- overall a $20-70/person
    # menu, cheapest confirmed item used per this project's budget-first
    # convention. Confirmed single location.
    "PINKY SWEAR": 100,
    # Greenwich Village bagel shop (9 Carmine Street, operating as
    # "Bagels on the Square"); a plain bagel, confirmed via the shop's
    # own menu. Confirmed single location.
    "PINNACLE BAGELS ON THE SQUARE": 125,
    # Chelsea sports bar (138 West 29th Street); a coffee, confirmed via
    # the bar's own menu -- overall a $7+/sandwich, $12/hot-dog menu,
    # cheapest confirmed item used per this project's budget-first
    # convention. Confirmed single location.
    "PIONEERS BAR & LOUNGE": 200,
    # East Harlem Mexican restaurant (166 East 118th Street); Sopes,
    # confirmed via aggregated delivery-platform menu listings. Confirmed
    # single location.
    "PIPO'S": 1200,
    # Harlem Italian restaurant (125 La Salle Street); Roasted Garlic
    # Bread, confirmed via aggregated menu listings -- overall a
    # $20-30+/entree menu, cheapest confirmed item used per this
    # project's budget-first convention. Confirmed single location.
    "PISTICCI RESTAURANT": 1000,
    # Lower East Side kosher pita restaurant (11 Delancey Street,
    # operating as "PitaBar NYC"); Herb French Fries (Large), confirmed
    # via the restaurant's own menu -- overall a $20-26/sandwich menu,
    # cheapest confirmed item used per this project's budget-first
    # convention. Confirmed single location.
    "PITA BAR": 800,
    # Midtown East kosher Mediterranean restaurant (1083 2nd Avenue,
    # operating as "Pita Grill Kosher"); a salad or hummus plate (tied
    # cheapest), confirmed via aggregated menu listings. Confirmed
    # single location.
    "PITA GRILL": 895,
    # Financial District Greek rotisserie restaurant (25 Cedar Street,
    # operating as "Pita Press Greek Rotisserie"); a Chicken Pita,
    # confirmed via aggregated menu listings. Confirmed single location.
    "PITA PRESS / CEDAR LOCAL": 1510,
    # Chelsea pizza counter (526 7th Avenue); a cheese slice, confirmed
    # via the counter's own delivery-platform listing. Confirmed single
    # location.
    "PIZZA BITES": 299,
    # Harlem pizzeria (26C Macombs Place); French Fries, confirmed via
    # aggregated menu listings -- overall a $22-30/pie menu, cheapest
    # confirmed item used per this project's budget-first convention.
    # Confirmed single location.
    "PIZZA BY LUCILLE'S": 1000,
    # Lower East Side/Chinatown pizza counter (34 Canal Street); a cheese
    # slice, confirmed via the counter's own delivery-platform listing.
    # Confirmed single location.
    "PIZZA CAFE": 300,
    # Upper East Side/Yorkville pizzeria (1760 1st Avenue); a regular
    # cheese pizza, confirmed via aggregated menu listings -- a specific
    # slice price wasn't sourced, so the smallest confirmed whole-pie
    # price is used per this project's budget-first convention.
    # Confirmed single location.
    "PIZZA CITY": 1400,
    # Upper West Side Roman-style pizzeria (2060 Broadway); a Rossa
    # Pizza slice, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "PIZZA COLLECTIVE": 425,
    # East Village pizzeria (109 1st Avenue); a pizza slice (two for
    # $10, confirmed via the restaurant's own delivery-platform
    # listing). Confirmed single location.
    "PIZZA DAA NAPOLI": 500,
    # Midtown East pizzeria and bagel shop (621 2nd Avenue, operating as
    # "Pizza Daa Roma & Bagel"); a classic cheese slice, confirmed via
    # aggregated menu listings. Confirmed single location.
    "PIZZA DAA ROMA": 450,
    # Financial District pizzeria (20 Beaver Street); Buffalo Wings and
    # Fries, confirmed via aggregated menu listings -- overall a
    # $22-35/pie menu, cheapest confirmed item used per this project's
    # budget-first convention. Confirmed single location.
    "PIZZA ETALIA": 895,
    # Midtown pizza counter (31 West 46th Street); a regular cheese
    # slice, confirmed via aggregated menu listings. Confirmed single
    # location -- distinctly addressed from the unrelated "Pizza Foto
    # Cafe" (1693 Broadway) skipped below.
    "PIZZA FOTO": 300,
    # Chelsea pizzeria (171 West 23rd Street); Garlic Knots (4 pieces),
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "PIZZA GAGA": 150,
    # Lower East Side pizzeria (147 East Houston Street); the NYC
    # Classic Cheese Slice, confirmed via the restaurant's own menu.
    # Confirmed single location.
    "PIZZA LOVES SAUCE": 550,
    # Upper East Side pizzeria (876 Lexington Avenue); a regular cheese
    # slice, confirmed via the restaurant's own delivery-platform
    # listing. Confirmed single location.
    "PIZZA NAPOLI": 350,
    # Upper East Side pizzeria (1233 1st Avenue); a regular cheese
    # slice, confirmed via aggregated menu listings. Confirmed single
    # location.
    "PIZZA PARK": 350,
    # Upper West Side pizzeria (528 Columbus Avenue); Garlic Knots (5
    # pieces), confirmed via aggregated menu listings. Confirmed single
    # location.
    "PIZZA PETE'S": 295,
    # Washington Heights pizzeria (123 Nagle Avenue); a Margherita Pizza
    # Slice, confirmed via aggregated menu listings. Confirmed single
    # location.
    "PIZZA POINT": 499,
    # East Village pickup-only pizzeria (38 Avenue B, operating as
    # "Potenza Centrale"); a Marinara slice, confirmed via the
    # restaurant's own menu. Confirmed single location.
    "PIZZA POTENZA CENTRALE": 250,
    # Hell's Kitchen pizzeria (600 West 57th Street); a cheese slice,
    # confirmed via aggregated menu listings. Confirmed single location.
    "PIZZA SHACK": 350,
    # Hell's Kitchen pizzeria (754 10th Avenue); a regular NYC thin-crust
    # cheese slice, confirmed via aggregated menu listings. Confirmed
    # single location.
    "PIZZA SPOT HELLS KITCHEN": 300,
    # Midtown Italian restaurant and pizzeria (69 West 55th Street,
    # operating as "PizzArte"); a Bruschetta, confirmed via aggregated
    # menu listings -- overall a $30-and-under menu, cheapest confirmed
    # item used per this project's budget-first convention. Confirmed
    # single location.
    "PIZZARTE": 1200,
    # Union Square personal-sized Neapolitan pizza counter (38 Union
    # Square East); a Margherita Pizza, confirmed via aggregated menu
    # listings. Confirmed single location.
    "PIZZAZZ": 1500,
    # Washington Heights pizzeria (3789 Broadway); Garlic Knots,
    # confirmed via aggregated menu listings. Confirmed single location.
    "PIZZERIA L'ANTICA": 225,
    # Upper East Side Jewish delicatessen (1215 3rd Avenue); Chopped Egg
    # & Onion, confirmed via aggregated menu listings -- overall a
    # $20-30/person menu, cheapest confirmed item used per this
    # project's budget-first convention. Confirmed single location.
    "PJ BERNSTEIN DELI": 695,
    # Midtown Irish pub (906 7th Avenue at 57th Street); a cup of soup,
    # confirmed via aggregated menu listings. Confirmed single location.
    "PJ CARNEY'S": 300,
    # East Village Mediterranean tapas/tasting bar (192 East 2nd
    # Street); a happy-hour glass of wine, confirmed via the bar's own
    # happy hour listing -- overall a $31-50/person menu, cheapest
    # confirmed item used per this project's budget-first convention.
    # Confirmed single location.
    "PLADO": 1000,
    # Hell's Kitchen taco restaurant (705 9th Avenue); a Nopales & Corn
    # taco, confirmed via the restaurant's own menu. Confirmed single
    # location.
    "PLANET TACO": 350,
    # Batch 101 -- closes the batch 100 web-search-budget gap
    # (candidates alphabetically after "Planet Taco" that batch 100
    # never reached), plus a few more names into new "Po-" territory.
    #
    # Hell's Kitchen vegan Vietnamese/pan-Asian takeout window (881 10th
    # Avenue); plant-based chicken nuggets, confirmed via a delivery
    # listing. A web search initially conflated this with the
    # unrelated "Blossom" vegan restaurant group (Upper West
    # Side/Greenwich Village, founded 2005 by different owners) purely
    # on name similarity -- confirmed via the restaurant's own site
    # that 881 10th Ave is this business's only location, distinct
    # from "Blossom."
    "PLANT BLOSSOM": 950,
    # East Harlem dessert bar, "Plate of Cake" (1966 3rd Avenue); a
    # sugar cookie, confirmed via the bakery's own Toast ordering page.
    # Has a second location in Jersey City, NJ -- outside this
    # project's Manhattan scope, same convention as Mastro's
    # Steakhouse/Maxi's Noodle 3 -- kept.
    "PLATE OF CAKE": 199,
    # The James Beard Foundation's "Good To Go by JBF" fast-casual
    # kiosk inside Pier 57's Market 57 food hall (25 11th Avenue) --
    # the DOHMH row's combined name also includes "Platform," JBF's
    # separate ticketed tasting-room/event space at the same address,
    # which is not itself public walk-in dining. Priced for the public
    # Good To Go counter only: a vegan tomato soup, confirmed via the
    # kiosk's own menu coverage. Confirmed single location (a one-off
    # kiosk launched 2023).
    "PLATFORM/GOOD TO GO": 700,
    # Upper West Side Mexican restaurant (320 Amsterdam Avenue) that
    # shares its address with the West Side Comedy Club (the club's
    # after-show entrance runs through the restaurant, food is sent
    # downstairs) -- a real public restaurant, not just a club
    # concession. A taco, confirmed via the restaurant's own online
    # ordering menu. Confirmed single location.
    "PLAYA BETTY'S / WEST SIDE COMEDY CLUB": 500,
    # Chelsea Mexican taqueria inside the Starrett-Lehigh Building (601
    # West 26th Street); chips and guacamole, confirmed via the
    # restaurant's own ordering site. Confirmed single location.
    "PLOO": 749,
    # East Harlem Thai restaurant (1575 Lexington Avenue); a chicken
    # satay appetizer, confirmed via an aggregated delivery-menu
    # listing. No evidence found of any other location.
    "PLUE": 1000,
    # Upper West Side Vietnamese restaurant (210 West 94th Street);
    # crispy spring rolls, confirmed via an aggregated delivery-menu
    # listing. No evidence found of any other location.
    "PLUM": 798,
    # Koreatown late-night Korean pub/soju bar (15 West 32nd Street,
    # 2nd floor); a bowl of ramyun, confirmed via an aggregated
    # delivery-menu listing. Confirmed single location, open since 2006.
    "POCHA 32": 999,
    # Midtown East upscale seafood restaurant in the MetLife Building
    # near Grand Central (200 Park Avenue), from chef Franklin Becker;
    # the Kyoto-LA bento box from its "Bento By Point Seven" lunch
    # counter, confirmed via the bento menu's own PDF coverage.
    # Confirmed single location.
    "POINT SEVEN": 2250,
    # Upper West Side kosher Mexican restaurant, "Polanco Social" (474
    # Columbus Avenue; a 2025 opening) -- a bass taco, confirmed via a
    # secondhand menu listing. A separate website gives the address as
    # 476 Columbus Avenue, the same block as the DOHMH row; treated as
    # ordinary source variance per the Moc Mac precedent (batch 78), not
    # a wrong-business risk. Confirmed single location.
    "POLANCO": 1900,
    # East Harlem sit-down Indian restaurant (2321 1st Avenue, across
    # from Hunter College's East Harlem campus); a plain nan bread,
    # confirmed via an aggregated delivery-menu listing. Confirmed
    # single location.
    "POLASH INDIAN RESTAURANT": 299,
    # Batch 102. The "Poke Bowl" generic cluster (10 DOHMH-listed
    # addresses) turned out to be the real pokebowlny.com chain (8+
    # Manhattan locations, founded 2017, franchised); skipped outright
    # without per-address research. "Pokeworks" (3 addresses) and
    # "Pollo Campero" (3 addresses) are likewise confirmed chains,
    # skipped on brand recognition. "Pokeme/Gong Cha" (925 Lexington
    # Avenue) is a Gong Cha bubble-tea franchise location (Gong Cha is
    # a large international chain) selling poke as a side concept;
    # skipped as a chain storefront. "Pop Empanada NYC" is confirmed to
    # have 2 Manhattan locations (245 W 46th St and 772 9th Ave);
    # skipped as a small real chain. "Pop's Eat-Rite" (123 Saint Marks
    # Place) was a pandemic-era pop-up that closed permanently before
    # 2023 (EV Grieve, Facebook); skipped as closed. "Popeyes Louisiana
    # Kitchen" and "PopUp Bagels"/"Pop Up Bagels" (7 addresses) are
    # confirmed national chains, skipped on brand recognition.
    #
    # Midtown West Hawaiian poke counter (1333 Broadway); confirmed via
    # web search to be the only "Poke Bar" location in NYC (distinct
    # from the "Poke Bowl" chain above). Small bowl, the cheapest
    # listed food item (not a drink). Confirmed single location.
    "POKE BAR": 1750,
    # Hell's Kitchen poke counter (357 W 49th Street, in the Worldwide
    # Plaza courtyard); a signature poke bowl, confirmed via its own
    # delivery-menu listings. Confirmed single location.
    "POKE INN": 1425,
    # East Village poke/sushi spot (441 East 9th Street), doing
    # business online as "Poke and Roll Sushi"; a 2-protein poke bowl,
    # the cheapest listed food item. Confirmed single location.
    "POKE N' ROLL": 2295,
    # Yorkville sit-down Japanese/sushi restaurant (343 East 85th
    # Street), doing business online as "Poke Japanese Restaurant"; an
    # edamame appetizer, the cheapest listed food item. Confirmed
    # single location.
    "POKE RESTAURANT": 400,
    # West Village poke counter (162 West 4th Street), doing business
    # online as "PokeRice"; a miso soup, the cheapest listed food item.
    # Confirmed single location.
    "POKE RICE": 250,
    # SoHo poke/sushi counter (447 Broadway), doing business online as
    # "Poke Sushi Works"; an onigiri, tied with miso soup as the
    # cheapest listed food item. Confirmed single location (the
    # "Broadway Poke & Sushi" of the same search results is an
    # unrelated Seattle business).
    "POKE SUSHI": 549,
    # Upper West Side poke counter (200 West 106th Street), doing
    # business as "Pokedoke Inc"; a signature bowl, the cheapest listed
    # food item. Confirmed single location.
    "POKEDOKE": 1595,
    # Upper West Side old-style Italian restaurant known for its
    # meatballs (71 West 71st Street); a sauced-meatball appetizer, the
    # cheapest listed food item. Confirmed single location.
    "POLPETTE 71": 1500,
    # Midtown French market/bakery just off the lobby of the Lotte New
    # York Palace hotel (455 Madison Avenue); a pain au chocolat, the
    # cheapest listed food item. Confirmed single location.
    "POMME PALAIS": 350,
    # Upper West Side Italian restaurant (229 Columbus Avenue); a
    # vongole oreganata appetizer, the cheapest listed food item.
    # Confirmed single location (no other locations found).
    "POMODORO ROSSO": 1000,
    # Hell's Kitchen Mexican restaurant (420 West 49th Street), doing
    # business as "Ponche Taqueria & Cantina"; a house taco, the
    # cheapest listed food item. Confirmed single location.
    "PONCHE TAQUERIA": 525,
    # Harlem French/Senegalese bistro (144 West 139th Street / 2375
    # Adam Clayton Powell Blvd, the same corner building); a croque
    # monsieur, the cheapest listed non-drink food item. Confirmed
    # single location.
    "PONTY BISTRO": 1400,
    # Nolita bagel shop (55 East Houston Street), doing business as
    # "Pop's Bagels NOLITA"; a bagel with schmear, the cheapest listed
    # food item. Confirmed single location (the shop's own domain name
    # ties it to this one neighborhood).
    "POP'S BAGELS NOLITA": 400,
    # Times Square/Hell's Kitchen pizzeria (360 West 42nd Street),
    # doing business as "Pop's Pizzas" / "Pop's Pizza at Time Square";
    # a plain cheese slice. Despite the generically similar name to the
    # other "Pop's/Pops Pizza" DOHMH rows nearby, no confirmed common
    # ownership was found linking this address to the others (a
    # marketing blurb calling a *different*, separately-branded "Famous
    # Pop's Pizzas" at 840 8th Avenue a "local favorite with multiple
    # locations" does not establish a chain here); priced individually
    # per the generic-pizza-shop-name convention (batch 99). NOTE: the
    # DOHMH row stores this name with a curly right-single-quote
    # (U+2019), not a straight apostrophe -- the dict key below
    # preserves that exact character so the update query matches.
    "POP’S PIZZA": 400,
    # Hell's Kitchen pizzeria (975 8th Avenue, near 57th Street), doing
    # business as "Pop's Pizzas"; a plain cheese slice, confirmed via
    # multiple independent delivery-menu listings. Priced individually
    # from the 360 West 42nd Street location per the generic-pizza-
    # shop-name convention; no common ownership was confirmed.
    "POPS PIZZA": 300,
    # East Village pizzeria (223 Avenue B), doing business as "Pop's
    # Pizza of East Village"; a cheese slice, the cheapest listed food
    # item. Distinctly branded from the other "Pop's/Pops Pizza" rows;
    # priced individually. Confirmed single location.
    "POP'S PIZZA OF EAST VILLAGE": 516,
    # East Village American restaurant/event space (505 East 12th
    # Street); a mac & cheese, tied with the "Poppy Pot" as the
    # cheapest listed food item. Confirmed single location.
    "POPPY": 1600,
    # Batch 103. "Posh Pop Bakeshop" (315 West 39th St, 483 Columbus
    # Ave) confirmed as a real 3-location chain (a third on Bleecker
    # Street); skipped outright. "Potbelly"/"Potbelly Sandwich Shop"
    # (11 addresses combined) and "Pret-A-Manger"/"Pret A Manger" (2
    # addresses) are pre-identified national chains, skipped on brand
    # recognition without fresh research. "Poulette" (304 East 49th
    # St, 790 9th Ave) and the combined "Poulette / Croquant" row (88
    # Fulton St) are confirmed to be the same NYC French rotisserie-
    # chicken concept (poulettenyc.com lists all 3 addresses); skipped
    # as one chain. "Previti Pasta & Pizza" (341 Lexington Ave) and
    # "Previti Pizza" (122 East 41st St, 344 East 34th St) are
    # confirmed the same family-run 3-location pizzeria (owner Paul
    # Previti, previtipizza.com/locations lists all 3); skipped as one
    # chain. "Prince Tea House" (134 Bowery, 204 East 10th St, 324 5th
    # Ave) is a real multi-location tea-house chain that started in
    # Flushing in 2014 and expanded across NYC, Philadelphia, and New
    # Jersey; skipped as a chain. "Profit Chinese Food" (643 2nd Ave)
    # and "Profit Restaurant" (430 3rd Ave) are confirmed, via
    # profitchinese.com's own locations page (which lists both
    # addresses plus a third at 538 2nd Ave, all under Profit Chinese
    # Restaurant, Inc., principal Tony Tien), to be the same small
    # chain; skipped. "Pressed" (1285 1st Ave, 383 West 31st St) is
    # confirmed to be Pressed Juicery, an 11+ location NYC chain;
    # skipped. "Powerhouse Gym" (158 West 27th St) is a national gym
    # franchise with its own branded fuel-bar food concession; skipped
    # as a chain location, not independent.
    #
    # Several names were skipped for lacking a confirmable per-item
    # food menu or public food service, not for being chains:
    # "Portable Provisions" (220 East 81st St) is a catering company
    # with only per-person event pricing, no standalone menu found;
    # "Postcard" (31 Carmine St) is confirmed permanently closed as of
    # October 2026; "Press Room" (4 Penn Plaza) could not be reliably
    # distinguished from several unrelated same-named businesses in
    # other cities, so no price was sourced with confidence; "Prive"
    # (119 Essex St) is a private event space with custom per-event
    # food pricing and no fixed menu; "Producers Club Theatre" (358
    # West 44th St) is confirmed to serve no food or drink at all. On
    # this project's established not-public-access ground, three
    # confirmed corporate/employee cafeterias were also skipped:
    # "Price Waterhouse Cafeteria" (300 Madison Ave), "Proskauer Rose"
    # (11 Times Square, a law firm), and "Providence Equity" (31 West
    # 52nd St, an investment firm).
    #
    # Chelsea gastropub (271 11th Avenue), doing business as
    # "Porchlight"; deviled eggs, the cheapest listed food item.
    # Confirmed single location (porchlightbar.com).
    "PORCHLIGHT": 600,
    # Hudson Square Israeli restaurant (350 Hudson Street); a batata
    # (potato) dish, the cheapest listed food item. Confirmed single
    # location.
    "PORT SA'ID": 1300,
    # Chelsea Italian restaurant (126 West 18th Street) from chef
    # Alfred Portale, in a former 19th-century carriage house; a
    # focaccia, the cheapest listed food item. Confirmed single
    # location.
    "PORTALE": 1200,
    # Chelsea Argentine restaurant (299 10th Avenue), doing business as
    # "Porteno"; a single empanada ("from $7"), the cheapest listed
    # food item. Confirmed single location.
    "PORTENO": 700,
    # East Village breakfast/brunch restaurant (217 East 3rd Street),
    # established 2016; a fried chicken biscuit, the cheapest listed
    # food item. Confirmed single location.
    "POST": 1600,
    # Washington Heights pool hall (154 Post Avenue); a fries and
    # longaniza plate, the cheapest listed food item (not table-rental
    # or hookah pricing). Confirmed single location.
    "POST BILLIARDS CAFE": 2000,
    # Gramercy Park sit-down pizza restaurant (310 2nd Avenue), doing
    # business as "Posto NYC Thin Crust"; a 9-inch plain pizza, the
    # cheapest listed food item. Confirmed single location.
    "POSTO THIN CRUST PIZZA": 1500,
    # Chinatown Cantonese-American restaurant (133 Chrystie Street), a
    # 2025 MICHELIN Guide Bib Gourmand pick; a pork and chive
    # potsticker appetizer, the cheapest listed food item. Confirmed
    # single location.
    "POTLUCK CLUB": 1500,
    # Upper West Side rotisserie-chicken restaurant (590 Amsterdam
    # Avenue); hand-cut French fries, the cheapest listed food item.
    # Confirmed single location.
    "POULET SANS TETE": 900,
    # Financial District Korean restaurant (29 John Street); a kimchi
    # side, the cheapest listed food item. Confirmed single location.
    "POWER BOWLS": 599,
    # NYU-area Thai restaurant (88 University Place); a garden roll
    # appetizer, the cheapest listed food item. Confirmed single
    # location.
    "PRANAKHON": 1400,
    # Midtown West hawker stall inside the Urban Hawker food hall (135
    # West 50th Street), doing business as "Prawnaholic Collections";
    # a stir-fry garlic yu choy side, the cheapest listed food item.
    # Confirmed single location.
    "PRAWNAHOLIC": 1295,
    # Inwood sports bar/lounge (104 Dyckman Street), doing business as
    # "PreGame Dyckman"; a side dish (coconut rice, tostones, yucca
    # fries, or similar), the cheapest listed food item. Confirmed
    # single location.
    "PreGame Dyckman": 600,
    # Midtown deli near Carnegie Hall (856 7th Avenue), doing business
    # as "Premier Deli Cafe"; a cheese omelet sandwich, the cheapest
    # listed food item. Confirmed single location.
    "PREMIER DELI CAFE": 550,
    # Lower East Side bar/restaurant (96 Orchard Street); a side dish
    # (crudite, pita chips, or chips), the cheapest listed food item.
    # Confirmed single location.
    "PRESENT MOMENTZ": 240,
    # Harlem restaurant (559 Lenox Avenue), doing business as "Presto
    # Fresh Cafe"; a California wrap, the cheapest listed food item.
    # Confirmed single location.
    "PRESTO FRESH CAFE": 895,
    # Lower East Side cocktail bar (101 Rivington Street), doing
    # business as "Pretty Ricky's"; smoked chicken wings, the cheapest
    # sourced regular-menu food item (not a happy-hour-only price).
    # Confirmed single location.
    "PRETTY RICKY'S": 1400,
    # Tribeca restaurant/lounge off the lobby of the Frederick Hotel
    # (95 West Broadway), doing business as "Primo's"; a meatball
    # appetizer, the cheapest listed food item. Confirmed single
    # location.
    "PRIMO'S": 2700,
    # Upper East Side Italian restaurant (1226 Second Avenue), a
    # longtime celebrity-frequented spot; a polenta appetizer, the
    # cheapest listed food item. Confirmed single location.
    "PRIMOLA": 1500,
    # East Village deli (59 4th Avenue), doing business as "Prince Deli
    # & Juice Bar" / "Prince Deli & Market"; an order of french fries,
    # the cheapest listed food item. Confirmed single Manhattan
    # location (a same-named Brooklyn listing, if related, is outside
    # Manhattan scope and doesn't affect this row either way).
    "PRINCE DELI & JUICE BAR": 399,
    # Theater District steakhouse (140 West 46th Street), doing
    # business as "Prime Catch"; a Caesar salad, the cheapest listed
    # food item. Confirmed single location.
    "PRIME CATCH 46": 1400,
    # Midtown West sports bar (215 West 40th Street); fried green
    # tomatoes, tied with rib tips as the cheapest listed starter.
    # Confirmed single location.
    "PRINTERS ALLEY": 1100,
    # East 2nd Avenue Chinese restaurant (1026 2nd Avenue), doing
    # business as "Profit Chinese Restaurant" on its own profitnewyork.com
    # site -- a different domain and phone number from the confirmed
    # "Profit Chinese Restaurant, Inc." 3-location chain (538/643 2nd
    # Ave and 430 3rd Ave, on profitchinese.com), so treated as an
    # unrelated, separately-owned business despite the similar name; an
    # egg roll, the cheapest listed food item. Confirmed single
    # location.
    "PROFIT CHINESE RESTAURANT": 300,
    # Upper West Side New American restaurant/bar (503 Columbus Avenue);
    # blistered shishito peppers, the cheapest listed food item.
    # Confirmed single location.
    "PROHIBITION": 800,
    # FiDi pizzeria (114 Liberty Street), doing business as "Pronto
    # Pizza & Empanadas"; a cheese pizza slice, the cheapest listed
    # food item. Confirmed single location.
    "PRONTO PIZZA": 435,
    # Theater District vegan restaurant (246 West 48th Street), doing
    # business as "P.S. Kitchen"; an order of french fries, the
    # cheapest listed food item. Confirmed single location.
    "PS KITCHEN": 800,
    # Greenwich Village "Bitcoin bar" (85 Washington Place); an NY
    # Style hot dog, the cheapest listed food item. A second location
    # opened in Washington, DC in late 2025, but this remains the only
    # Manhattan location -- same multi-city-but-single-Manhattan-row
    # pattern as Roberta's/NADC Burger/etc.
    "PUBKEY": 700,
    # Columbia University-area espresso bar (420 West 118th Street);
    # a single espresso, the cheapest listed menu item (no sourced
    # food-item price found). Confirmed single location -- not
    # affiliated with the similarly-named, now-closed "Pubblico
    # Espresso Bar" on MacDougal Street.
    "PUBLIQUE ESPRESSO": 300,
    # Lower East Side Mexican restaurant (88 Essex Street), doing
    # business as "Puebla Mexican Food"; huevos rancheros, the
    # cheapest listed food item. Confirmed single location.
    "PUEBLA MEXICAN FOOD": 800,
    # Tribeca corner pub (81 Hudson Street) serving Alidoro Italian
    # sandwiches by day; an order of "Puffy Fries," the cheapest
    # listed food item. Confirmed single location.
    "PUFFY'S TAVERN": 400,
    # Little Italy Italian restaurant (189 Hester Street), a
    # longtime neighborhood spot; spaghetti with tomato sauce, the
    # cheapest listed entree. Confirmed single location.
    "PUGLIA": 1095,
    # Chelsea Market coffee bar (75 9th Avenue); a single espresso,
    # the cheapest listed menu item. Confirmed single location.
    "PULLEY COFFEE BAR": 385,
    # Murray Hill soy-chaap restaurant (110 Lexington Avenue), doing
    # business as "Punjabi Chaap Manhattan"; a chaap wrap, the
    # cheapest listed food item. Part of a real Canada-founded
    # "Punjabi Chaap Corner"/"Punjabi Chaap USA" chain with other US
    # locations in Queens, Long Island and New Jersey, but this is its
    # only Manhattan location -- same multi-city-but-single-Manhattan-
    # row pattern as Roberta's/NADC Burger/PubKey/etc.
    "PUNJABI CHAAP CORNER": 1499,
    # East Village Indian deli (75 2nd Avenue), doing business as
    # "Punjabi Spice & Deli"; a samosa burger, the cheapest listed
    # food item. Confirmed single location.
    "PUNJABI SPICE": 500,
    # Washington Heights Dominican restaurant (1464 St Nicholas
    # Avenue); an order of fried plantains, the cheapest listed side.
    # Confirmed single location.
    "PUNTO DE SABOR": 200,
    # Upper East Side poke/sushi spot (1457 3rd Avenue), doing
    # business as "Pure Poke"; an edamame side, the cheapest listed
    # menu item. Confirmed single location -- not part of the
    # "Poke Bowl" chain excluded in batch 102.
    "PURE POKE": 550,
    # Hell's Kitchen Thai restaurant (766 9th Avenue), doing business
    # as "Pure Thai Cookhouse"; pad Thai, fried rice, pad see ew, and
    # green curry are all tied as the cheapest listed entrees.
    # Confirmed single location.
    "PURE THAI RESTAURANT": 2000,
    # Morningside Heights cafe/market/event space (285 West 110th
    # Street); a frozen broccoli cheddar soup, the cheapest sourced
    # prepared-food price found (no sandwich price was confirmable).
    # Confirmed single location.
    "PURPLE WAVES": 1100,
    # Meatpacking District indoor mini-golf-and-bar venue (446 West
    # 14th Street), doing business as "Puttery"; an order of chips &
    # dip, the cheapest listed food item. Part of a real 10-city
    # national "Puttery" chain, but this is its only NYC location --
    # same multi-city-but-single-Manhattan-row pattern as Roberta's/
    # NADC Burger/PubKey/Punjabi Chaap Corner/etc.
    "PUTTERY / BOMBA / RORY'S ROOFTOP / EASY TIGER / HIGH LINE COMEDY CLUB": 1500,
    # Rockefeller Center rink-level taqueria (30 Rockefeller Plaza),
    # doing business as "Puya Tacos de Puebla"; a genuinely public,
    # walk-in counter (not a corporate-building cafeteria); a
    # vegetarian taco, tied as the cheapest listed item. Confirmed
    # single location.
    "PUYA": 575,
    # Upper East Side coffee shop/deli (535 East 70th Street); a
    # chicken sandwich, tied with a bagel-with-egg-and-cheese as the
    # cheapest listed food item. Confirmed single location.
    "PYRAMID COFFEE COMPANY": 399,
    # East Harlem buffet-and-deli (107 East 125th Street); pancakes,
    # french toast, and an egg/cheese/beef-bacon sandwich are all tied
    # as the cheapest listed food items. Confirmed single location.
    "Q & N BUFFET & DELI": 549,
    # East Harlem 24-hour deli (1414 Madison Avenue at East 98th
    # Street), doing business as "Q-MarQet"; a grilled cheese, the
    # cheapest listed food item. Confirmed single location.
    "Q MARQET": 700,
    # East Village coffee shop (630 1st Avenue); an espresso, the
    # cheapest listed menu item. Sister locations exist in Jackson
    # Heights and Astoria (Queens), but this is its only Manhattan
    # location -- same multi-city-but-single-Manhattan-row pattern as
    # Roberta's/NADC Burger/Mastro's Steakhouse/etc.
    "QAHWAH VALLEY": 450,
    # Chelsea Middle Eastern restaurant (180 9th Avenue); hummus, the
    # cheapest listed food item. Confirmed single location, no DB or
    # web-research evidence of other branches.
    "QANOON": 1200,
    # Greenwich Village arthouse cinema's bar/cafe (34 West 13th
    # Street), doing business as "Quad Bar"; a small order of
    # "Pretzel Pete's," the cheapest listed menu item. Single-venue
    # business, not a chain.
    "QUAD CINEMA / QUAD BAR": 125,
    # Midtown pizzeria (888 Avenue of the Americas); a pepperoni
    # slice, the cheapest confirmed delivery-listing price found (no
    # separate plain-cheese-slice price was confirmable). Confirmed
    # single location via the business's own ordering site.
    "QUALITY PIZZA": 495,
    # Lower East Side sushi spot (375 Broome Street); an edamame
    # side, the cheapest listed menu item. Confirmed single location.
    "QUAN SUSHI & GRILL": 605,
    # Upper East Side restaurant (1103 1st Avenue); a sweet potato
    # soup or soup of the day (tied), the cheapest listed menu item.
    # Its Greenwich Village sibling (226 Thompson Street) is reported
    # closed, leaving this as the only active location.
    "QUANTUM LEAP": 595,
    # Kips Bay restaurant (221 East 23rd Street); an empanada, the
    # cheapest listed food item. Checked for shared ownership with a
    # similarly-named but differently-spelled Bronx business ("Que
    # Rico Latin Cuisine") and found no DB or web evidence of a
    # connection -- confirmed single Manhattan location.
    "QUE RICO": 525,
    # Hudson Yards dessert kiosk inside Mercado Little Spain (501
    # West 30th Street), doing business as "Que Sweet!"; a xuxo de
    # crema pastry, the cheapest listed menu item. The host food hall
    # has other-city locations, but no evidence this specific kiosk
    # brand operates outside this one. Confirmed single location.
    "Que Sweet!": 500,
    # Upper East Side Peruvian restaurant (1634 Lexington Avenue),
    # formerly "Best Lexington Peruvian Food"; a papa rellena, the
    # cheapest listed menu item. Confirmed single location.
    "QUECHUA NOSTRA": 795,
    # Chinatown bakery (139 Centre Street); a spam-and-egg sandwich,
    # the cheapest listed menu item. The original "Queen Bakery" (150
    # Mott Street) is reported closed, leaving this as the only
    # active location of the name.
    "QUEEN BAKERY II": 300,
    # South Street Seaport cocktail bar (22 Peck Slip), doing
    # business as "Quick Eternity"; a sticky toffee pudding, the
    # cheapest listed food item despite being a bar-forward venue.
    # Confirmed single location.
    "QUICK ETERNITY": 1000,
    # Midtown Vietnamese restaurant (148 West 49th Street); a Hanoi
    # grilled-chicken-lemongrass banh mi, the cheapest listed menu
    # item. Confirmed single location.
    "QUICK PHO VIETNAMESE CUISINE": 1200,
    # West Village restaurant (27 Bedford Street); a guacamole,
    # tied with several other items as the cheapest listed menu
    # item. Confirmed single location.
    "QUIQUE CRUDO": 1800,
    # Washington Heights pizzeria (4250 Broadway); an order of garlic
    # knots (5 pcs), the cheapest reliably-sourced delivery-listing
    # price found (a $1.50 single-slice figure also appears but was
    # too low-confidence to use). A same-named Brooklyn storefront
    # exists, but only one active Manhattan location.
    "RA BROADWAY FAMOUS PIZZA": 250,
    # Times Square sushi restaurant (229 West 43rd Street), part of
    # the national "RA Sushi"/"RA Steak & Sushi" chain (12 locations
    # across several states); happy-hour edamame, the cheapest listed
    # menu item. Only one active Manhattan location, same multi-
    # city-but-single-Manhattan-row pattern as Qahwah Valley/Roberta's
    # /etc.
    "RA SUSHI": 300,
    # West Village cafe/wine bar (172 Waverly Place); an egg-and-
    # cheese sandwich or avocado toast (tied), the cheapest listed
    # food items. Confirmed single location.
    "RADIANT CAFE & WINE BAR": 1600,
    # Midtown pizzeria (142 West 49th Street); a regular cheese pizza
    # slice, the cheapest listed menu item. Confirmed single
    # location, unrelated to Radio City Music Hall despite the name.
    "RADIO CITY PIZZA": 300,
    # Midtown karaoke bar (3 West 35th Street); french fries, tied
    # with ramen and a cocktail-sausage order as the cheapest listed
    # food items. Confirmed single location.
    "RADIO STAR": 695,
    # Upper West Side Thai restaurant (844 Amsterdam Avenue), doing
    # business as "Raenu Continental Thai"; a tom kha soup, the
    # cheapest listed menu item. Confirmed single location.
    "RAENU THAI": 550,
    # Nolita bakery/cafe (290 Elizabeth Street), from the team behind
    # The Musket Room; a croissant, the cheapest listed menu item.
    # Confirmed single location.
    "RAF'S": 550,
    # West Village falafel counter (26 East 17th Street), doing
    # business as "Rainbow Falafel & Shawarma"; a falafel sandwich,
    # the cheapest listed menu item. Confirmed single location.
    "RAINBOW FALAFEL": 350,
    # Rockefeller Center fine-dining/event venue (30 Rockefeller
    # Plaza); its Sunday brunch (prix-fixe, $125/person before
    # gratuity/tax), its only publicly bookable à la carte-adjacent
    # price point -- the rest of the week is private-event buyouts
    # only. Priced on the same "upscale venue's only confirmable
    # price point" convention already used for Muje's and Mitani New
    # York's tasting menus and Mori's omakase.
    "RAINBOW ROOM": 12500,
    # Financial District Indian restaurant (53 Nassau Street); a
    # garlic naan, the cheapest listed menu item. Confirmed single
    # location.
    "RAJ'S INDIAN KITCHEN": 350,
    # East Village natural wine bar (45 1st Avenue); Güeyu Mar tinned
    # seafood, a confirmed menu item. Independent, single location.
    "RAKE": 2100,
    # East Village Middle Eastern restaurant (156 1st Avenue, relocated
    # from its original St. Marks Place spot; family-run since 1985),
    # not the same business as "Rake" despite the similar name. Falafel
    # sandwich, the cheapest confirmed item.
    "RAKKA": 650,
    # Midtown East Japanese restaurant (212 East 52nd Street) -- NOT
    # part of the "Raku NYC" udon chain (see skip note below); Sushi
    # Deluxe entree, a confirmed menu item. Single location.
    "RAKU IT'S JAPANESE": 2700,
    # Upper West Side Japanese restaurant (57 West 76th Street); same
    # physical restaurant as "RAKU JAPANESE" (identical address, a
    # duplicate DOHMH registration under two names) -- priced once here.
    # Sushi Regular entree, a confirmed menu item.
    "RAKU IT'S JAPANESE II": 2200,
    # West Village ramen counter (70 East 1st Street) from chef Rasheeda
    # Purdie; lox ramen, a confirmed menu item. Independent, single
    # location.
    "RAMEN BY RA": 2700,
    # West Village tonkotsu ramen shop (48 Carmine Street); a real
    # Japan-origin chain (NY/Seattle/Vancouver), but only one active
    # Manhattan location -- priced per the multi-city-single-Manhattan-
    # location convention. Classic (signature tonkotsu) ramen.
    "RAMEN DANBO": 1600,
    # Flatiron ramen shop (435 Park Avenue South); confirmed single
    # location. Tonkotsu/Chicken Miso/Tan Tan ramen, a confirmed menu
    # item.
    "RAMEN GOKU": 2000,
    # Washington Heights ramen shop (3952 Broadway); confirmed single
    # location. Pork miso ramen, a confirmed menu item.
    "RAMEN KU-RAKU": 1850,
    # Upper East Side ramen shop (1574 2nd Avenue); confirmed single
    # location. Spicy miso ramen, a confirmed menu item.
    "RAMEN MEIJIN": 2300,
    # Greenwich Village ramen shop (1 University Place); confirmed
    # single location. Shio/Tan Tan/Shoyu ramen, all the same price.
    "RAMEN TAKUMI": 1900,
    # West Village ramen shop (469 6th Avenue); confirmed single
    # location. Tonkotsu ramen, a confirmed menu item.
    "RAMEN YA": 1895,
    # Midtown Italian restaurant (16 East 39th Street); confirmed single
    # location. Pollo Ramerino, the cheapest confirmed entree.
    "RAMERINO": 3400,
    # Garment District espresso bar (265 West 37th Street); confirmed
    # single location. Specialty latte, a confirmed menu item.
    "RAMINI ESPRESSO BAR": 600,
    # Lincoln Square seafood restaurant (49 West 64th Street, through-
    # block from 50 West 65th); the DOHMH name joins it with "Rampoldi,"
    # an affiliated Italian concept sharing the same split space. The
    # chain's other Manhattan location (Atlantic Grill East Side, 1341
    # 3rd Avenue) has since closed, leaving this as its only active
    # Manhattan location -- priced, not skipped. Salmon bearnaise, a
    # confirmed menu item.
    "RAMPOLDI / ATLANTIC GRILL": 4350,
    # Greenwich Village donut shop (185 Bleecker Street); a California-
    # based chain, but this is its only active Manhattan location --
    # priced per the multi-city-single-Manhattan-location convention.
    # Classic glazed donut, a confirmed menu item.
    "RANDY'S DONUTS": 280,
    # Upper East Side Indian restaurant (1393A 2nd Avenue); confirmed
    # single location. Chicken dum biryani, a confirmed menu item.
    "RANGOLI EXQUISITE INDIAN CUISINE": 2195,
    # East Harlem chicken-burger counter (2041 1st Avenue); confirmed
    # single location. Chicken sandwich on a roll, a confirmed menu
    # item.
    "RANO'S CHICKEN BURGERS": 750,
    # Midtown East upscale Korean restaurant (207 East 59th Street);
    # confirmed single location. Its 10-course tasting menu, the only
    # publicly confirmable price point -- same convention already used
    # for Muje, Mitani New York, Mori, and Rainbow Room.
    "RAON NYC": 25500,
    # Greenwich Village halal Malaysian/Thai/Singaporean restaurant (25
    # West 8th Street); confirmed single location. Curry laksa soup, a
    # confirmed menu item.
    "RASA": 1800,
    # Washington Heights Caribbean-Italian fusion counter (1548 Saint
    # Nicholas Avenue); confirmed single location. Goat curry roti, a
    # confirmed menu item.
    "RASTA-PASTA AND SALADS": 1600,
    # Upper East Side pub (1471 1st Avenue); confirmed single location.
    # Wings, a confirmed menu item.
    "RAVEN PUB": 1500,
    # Sutton Place vegan chocolate boutique (1053 1st Avenue); its wide
    # wholesale distribution through other retailers' shelves is not the
    # same as operating multiple Manhattan storefronts -- this is its
    # only flagship location. Dubai chocolate bar, a confirmed menu
    # item.
    "RAWMANTIC CHOCOLATE": 1999,
    # Lower East Side raw-vegan dessert shop (158 Orchard Street);
    # confirmed single location. Berry Bomb truffles, a confirmed menu
    # item.
    "RAWSOME TREATS": 1800,
    # SoHo Ray-Ban-branded restaurant (62 Prince Street) from chef
    # Pasquale Cozzolino (also of Ribalta); confirmed single location.
    # House pastrami sando, a confirmed menu item.
    "RAY-BAN HOUSE": 2000,
    # Lower East Side dive bar (177 Chrystie Street), celebrity-backed
    # (Justin Theroux, Nicholas Braun, Jon Neidich); confirmed single
    # location. Single burger, a confirmed menu item.
    "RAY'S": 1600,
    # Inwood pizza counter (500 West 215th Street); confirmed single
    # location. Grandma slice, a confirmed menu item.
    "RAY'S CORNER": 500,
    # Midtown pizzeria (829 7th Avenue, directly adjacent to the
    # separately-owned "Famous Original Ray's Pizza" at 831 7th Avenue
    # -- NYC's "Ray's Pizza" name is notoriously used by many legally
    # unrelated pizzerias); treated as that same storefront given the
    # one-door address gap. Regular cheese slice, a confirmed menu
    # item.
    "RAY'S PIZZA": 300,
    # East Village pizza-and-bagel shop (2 Saint Marks Place); confirmed
    # single location, unrelated to the "Ray's Pizza" trademark disputes
    # above. Pepperoni slice, a confirmed menu item.
    "RAY'S PIZZA BAGEL CAFE": 695,
    # Midtown restaurant/bar at the Gotham Hotel (16 East 46th Street);
    # confirmed single location. Fried chicken sandwich, a confirmed
    # menu item.
    "READING ROOM": 1900,
    # West Village prepared-foods/rotisserie shop (525 Hudson Street);
    # confirmed single location. Half rotisserie chicken with a side, a
    # confirmed menu item (delivery-platform price; in-store price may
    # differ slightly).
    "READY TO EAT": 2593,
    # East Village Turkish coffee shop/bakery (194 1st Avenue); confirmed
    # single location. Pastel de nata, a confirmed menu item.
    "RED BEARD": 300,
    # Bryant Park Winter Village seasonal kiosk (42 West 42nd Street), a
    # Brooklyn-based ("Red Hook," flagship 284 Van Brunt Street) small
    # chain with sister spots outside NYC but only this one Manhattan
    # presence, confirmed eligible per this project's Manhattan-only-
    # scope convention; open for its seasonal Oct-Jan run as of this
    # batch. Lobster bisque (cup), a confirmed menu item.
    "RED HOOK LOBSTER POUND": 850,
    # East Village bakery (68 East 1st Street); confirmed single
    # location. Confetti cookie, a confirmed menu item.
    "RED GATE BAKERY": 300,
    # Hamilton Heights/Harlem sandwich shop (701 Saint Nicholas Avenue);
    # confirmed single location. Egg & cheese sandwich, a confirmed menu
    # item.
    "RED KUP": 690,
    # East Village Indian restaurant (277 East 10th Street); confirmed
    # single location, unrelated to any other similarly-generic-named
    # Indian restaurant. Naan, a confirmed menu item.
    "RED ONION": 695,
    # Harlem Chinese takeout counter (112 East 116th Street); confirmed
    # single Manhattan DB row under this exact name -- "Red Star" is a
    # common generic Chinese-takeout name and no shared ownership with
    # any other same-named Harlem storefront was confirmed, so priced
    # individually per the same not-confirmed-as-the-same-brand
    # reasoning used for RA Broadway Famous Pizza (batch 105) and Profit
    # Chinese Restaurant (batch 103). Lake Tung Ting shrimp, the
    # cheapest confirmed menu item found.
    "RED STAR CHINESE FOOD": 1075,
    # LES ramen shop (201 Allen Street), a Boston-founded chain with a
    # Studio City/LA location too, but only this one Manhattan presence,
    # confirmed eligible per the Manhattan-only-scope convention. No. 3
    # garlic miso ramen, a confirmed menu item.
    "REDWHITE BONELESS RAMEN": 1795,
    # Midtown hotel rooftop bar (63 West 38th Street); confirmed single
    # location. Fries, a confirmed menu item.
    "REFINERY ROOFTOP": 900,
    # Midtown German beer hall (5 West 37th Street); confirmed single
    # location. Oktoberfest pretzel, a confirmed menu item.
    "REICHENBACH HALL": 999,
    # Hell's Kitchen pizzeria (288 8th Avenue); confirmed single
    # location. Cheese pizza slice, a confirmed menu item.
    "RELATE PIZZA": 250,
    # LES diner (245 East Houston Street); confirmed single location.
    # Banana cream pie, a confirmed menu item.
    "REMEDY DINER": 395,
    # Times Square hotel bar inside the Marriott Marquis, doing business
    # as "Bowtie Bar" (714 7th Avenue); confirmed single location.
    # Parmesan fries, a confirmed menu item.
    "RENAISSANCE TIMES SQUARE, MANAGED BY MERRITT HOSPITALITY LLC": 1500,
    # Inwood rooftop lounge (160 Dyckman Street); confirmed single
    # location. Chicharron de pollo, a confirmed menu item.
    "REPUBLICA": 1500,
    # Greenwich Village old-school bar/grill (70 University Place);
    # confirmed single location. Beer-battered onion rings, a confirmed
    # menu item.
    "RESERVOIR": 795,
    # Washington Heights Ecuadorian restaurant (538 West 207th Street);
    # confirmed single Manhattan DB row under this exact name -- a
    # similarly-named Ecuadorian restaurant at a different Washington
    # Heights address has no confirmed shared ownership, so priced
    # individually. Soup, the cheapest confirmed menu item.
    "RESTAURANTE ECUATORIANO GENESIS": 1000,
    # Washington Heights Mexican restaurant (1969 Amsterdam Avenue);
    # confirmed single location, unrelated to a same-named Bronx
    # business. Taco, a confirmed menu item.
    "RESTAURANTE LA ROSA": 520,
    # Midtown East Japanese restaurant open since 1963 (155 East 52nd
    # Street); confirmed single location. House salad, a confirmed menu
    # item.
    "RESTUARANT NIPPON": 700,
    # SoHo nonprofit ghost-kitchen restaurant (116 West Houston Street)
    # whose proceeds fund food-insecurity meals; its only public price
    # point is a fixed-price tasting menu, no a la carte option --
    # extending the Muje/Mitani New York/Mori/Rainbow Room tasting-menu-
    # only-price-point precedent. $100 tasting menu.
    "RETHINK FOOD @ CHEFSCAPE": 10000,
    # Times Square hotel restaurant/bar complex inside the Marriott
    # Marquis, doing business as "Revel & Rye" (1535 Broadway); confirmed
    # single location. Yogurt parfait, a confirmed menu item.
    "REVEL & RYE / BROADWAY LOUNGE / M CLUB": 900,
    # SoHo luncheonette, a sister concept to Raoul's (179 Prince Street);
    # confirmed single location. Crinkle-cut fries, a confirmed menu
    # item.
    "REVELIE LUNCHEONETTE": 600,
    # Meatpacking District rooftop restaurant inside the RH (Restoration
    # Hardware) flagship store, doing business as "RH Rooftop
    # Restaurant" (9 9th Avenue); confirmed single location. French
    # fries, a confirmed menu item.
    "RH F&B MEATPACKING": 1100,
    # East Village Neapolitan pizzeria (48 East 12th Street); confirmed
    # single location since 2013. Marinara pizza (whole pie, no by-the-
    # slice option), a confirmed menu item.
    "RIBALTA": 1900,
    # East Village restaurant (334 East 9th Street); confirmed single
    # location. Signature claypot dish, a confirmed menu item.
    "RICE BIRD": 2199,
    # SoHo Korean restaurant (204 Spring Street); confirmed single
    # location. Tofu bite set, a confirmed menu item.
    "RICE KITCHEN": 1200,
    # Hell's Kitchen Brazilian restaurant (688 10th Avenue); confirmed
    # single location. Pao de queijo (Brazilian cheese puffs), a
    # confirmed menu item.
    "RICE X BEANS": 1300,
    # Midtown East bagel shop (238 Madison Avenue); confirmed single
    # location. A bagel, a confirmed menu item.
    "RICO BAGEL": 325,
    # Tribeca market/restaurant (227 West Broadway); confirmed single
    # location. Half roasted chicken, a confirmed menu item.
    "RIGOR HILL MARKET": 2400,
    # Washington Heights Dominican restaurant, doing business as "El
    # Rinconcito Serie 56" (1650 Saint Nicholas Avenue); confirmed single
    # location. Especial del dia (rice, stewed chicken, beans, soda or
    # water), a confirmed menu item.
    "RINCONCITO SERIE 56 RESTAURANT": 1095,
    # SoHo restaurant (14 Spring Street); confirmed single location.
    # Avocado toast, a confirmed menu item.
    "RINTINTIN": 1000,
    # Hell's Kitchen 21+ drag-brunch venue (859 9th Avenue); confirmed
    # single location. Basic drink package, the cheapest confirmed price
    # point (food items all start at $30).
    "RISE BAR": 2900,
    # East Village Italian risotto restaurant (309 East 5th Street);
    # confirmed single location. Trio bruschetta di riso, a confirmed
    # menu item.
    "RISOTTERIA MELOTTI": 1700,
    # Harlem Italian restaurant (196 Lenox Avenue); confirmed single
    # location, no other same-named Manhattan restaurant found (a
    # same-named bakery brand exists in Brooklyn, outside this project's
    # scope). Tiramisu, a confirmed menu item.
    "RISTORANTE SETTEPANI": 1250,
    # SoHo gelato shop (195 Spring Street); confirmed single Manhattan
    # location, no second Manhattan location confirmed despite this
    # being an Italian gelato brand with outlets elsewhere. A bottle of
    # still water, the only officially listed menu price found (no
    # itemized gelato-cup price could be sourced).
    "RIVARENO GELATO": 350,
    # UWS Thai restaurant, doing business as "River Thai & Beyond" (1766
    # Amsterdam Avenue); confirmed single location. Crab rangoon, a
    # confirmed menu item.
    "RIVER THAI & BEYOND": 800,
    # Kips Bay restaurant from chef Tom Colicchio (450 East 29th Street);
    # confirmed single location. Butternut squash maple soup, a
    # confirmed menu item.
    "RIVERPARK": 1800,
    # West Village pizzeria (501 Hudson Street); confirmed single
    # Manhattan DB row under this exact name -- no "Rivoli Pizza"
    # original location could be confirmed elsewhere despite the "II" in
    # the name. Beef patty, a confirmed menu item.
    "RIVOLI PIZZA II": 350,
    # Murray Hill coffee shop (250 East 40th Street); confirmed single
    # Manhattan location. Coconut coffee cloud, a confirmed menu item.
    "ROAST": 850,
    # LES coffee shop (81 Orchard Street); its only other Manhattan
    # location (75 Greenwich Avenue, West Village) is confirmed closed
    # after its 10-year lease ended, leaving this as the brand's sole
    # active Manhattan location. Small coffee, a confirmed menu item.
    "ROASTING PLANT COFFEE": 200,
    # Restaurant inside the Museum of Arts and Design (2 Columbus
    # Circle), doing business as "Robert"; confirmed a genuine
    # public-access restaurant, not a members-only museum amenity.
    # Challah French toast, a confirmed menu item.
    "ROBERT": 1900,
    # Diamond District kosher espresso bar (50 West 47th Street);
    # confirmed single location. Espresso, a confirmed menu item.
    "ROBUSTA ESPRESSO BAR": 245,
    # Hell's Kitchen pizzeria (148 8th Avenue), owned by Nicola "Nick"
    # Accardi (also of Cola's); confirmed unrelated to the separately-
    # owned "Rocco's Steakhouse"/"Rocco Steakhouse" 2-location chain
    # researched in this same batch. Cheese slice, a confirmed menu
    # item.
    "ROCCO'S PIZZA": 350,
    # West Village gay bar (185 Christopher Street); confirmed single
    # location. "Trio of balls" (meatballs), a confirmed menu item.
    "ROCKBAR": 500,
    # East Village izakaya (351 East 14th Street); confirmed single
    # location. Gobo chips, a confirmed menu item.
    "ROCKMEISHA": 700,
    # UES pizzeria (607 2nd Avenue); confirmed single active Manhattan
    # location despite the "II" in the name. Mozzarella sticks, a
    # confirmed menu item.
    "ROCKY'S PIZZERIA & RESTAURANT II": 895,
    # West Village restaurant (1 Perry Street), part of the Casa Nela
    # restaurant group (same group as the skipped "Rosemary's" chain
    # researched this batch) but confirmed itself a single-location
    # concept, unlike Rosemary's. Meatballs, a confirmed menu item.
    "ROEY'S": 1700,
    # LES restaurant (67 Clinton Street); confirmed single location.
    # Sushi rice, a confirmed menu item.
    "ROKU NANA": 500,
    # Gramercy German restaurant (281 3rd Avenue); confirmed single
    # location. Chicken soup (tied with French onion soup), a confirmed
    # menu item.
    "ROLF'S": 1000,
    # Koreatown restaurant inside Food Gallery 32 (11 West 32nd Street);
    # confirmed single location. Avocado roll (tied with California
    # roll), a confirmed menu item.
    "ROLL & KATSU KITCHEN": 550,
    # Hell's Kitchen Colombian coffee shop, doing business as "Romeo and
    # Juliet Colombian Coffee" (555 West 42nd Street); confirmed single
    # location. Pan de queso, a confirmed menu item.
    "ROMEO & JULIET COFFEE HOUSE": 410,
    # East Village cocktail bar (118 Saint Marks Place); confirmed single
    # location. Tater tots, a confirmed menu item.
    "ROMEO'S": 1000,
    # LES/Chinatown-border Fujianese restaurant (38 Eldridge Street);
    # confirmed single location. Oxtail noodle soup, a confirmed menu
    # item.
    "RONG HANG RESTAURANT": 600,
    # UWS wellness cafe, doing business as "BeFit Clubhaus" (2681
    # Broadway); confirmed single location. Loose leaf tea, a confirmed
    # menu item.
    "ROOT OF ALL HEALTH": 500,
    # Chelsea pizzeria, a Chicago-area chain with locations in multiple
    # cities but only this one active Manhattan location, confirmed
    # eligible per the Manhattan-only-scope convention. Mozzarella
    # sticks, a confirmed menu item.
    "ROSATI'S PIZZA": 900,
    # Midtown East bakery/cafe inside Dover Street Market (160 Lexington
    # Avenue); confirmed single Manhattan location -- the Rose Bakery
    # brand is based in Paris/London, no second Manhattan location found.
    # House-made yogurt (tied with a scone), a confirmed menu item.
    "ROSE BAKERY": 400,
    # Midtown pizzeria inside 1 Penn Plaza; confirmed single location.
    # Cheese slice, a confirmed menu item.
    "ROSE PIZZA": 399,
    # West Village florist/cafe combo (7 Greenwich Avenue); confirmed
    # single location. CocoJune vegan yogurt, a confirmed menu item.
    "ROSECRANS": 375,
    # LES dessert shop (137 Avenue A); confirmed single location. Orange
    # cream amazake, a confirmed menu item.
    "ROSELLA": 900,
    # FiDi pizzeria (164 William Street); confirmed single location.
    # Garlic knots (4 pieces), a confirmed menu item.
    "ROSELLA'S PIZZERIA": 420,
    # Garment District adult-entertainment venue/steakhouse (50 West 33rd
    # Street); confirmed a real food menu exists alongside the
    # entertainment format; one Manhattan location, a small national
    # "Rick's" chain but in-scope per the Manhattan-only-scope
    # convention. Prix-fixe lunch menu, a confirmed menu item.
    "RICK'S CABARET": 1500,
    # Times Square hotel (Hotel Riu Plaza New York Times Square, 305 West
    # 46th Street) combining its "Fashion Bar & Kitchen" and grab-and-go
    # concepts in one DOHMH row; confirmed single location (a second
    # DOHMH row for the same hotel's "Theatre Buffet" concept exists
    # too, outside this batch's alphabetical range -- left for a future
    # batch). Three-course lunch special, a confirmed menu item.
    "RIU PLAZA (Fashion Bar & Kitchen, Grab & Go)": 1250,
    # LES bar/restaurant, doing business as "Rochelle's" at an address
    # commonly cited as 205 Chrystie Street (close enough to this DOHMH
    # row's 19 Stanton Street registration to be normal source variance
    # in the same block/building complex, not a wrong-business risk);
    # confirmed single location. Slippery sliders, a confirmed menu
    # item.
    "ROCHELLE'S / 205 CLUB": 400,
    # West Village pizzeria (304 West 14th Street); confirmed single
    # location. Garlic knots with marinara sauce, a confirmed menu item.
    "ROSETTA PIZZA": 350,
    # Rosie Dunn's Victorian Pub (729 3rd Avenue); part of a small bar
    # group (with Bayard's/Niall's) but each a distinct single-site
    # concept, not a duplicated "Rosie Dunn's" brand; confirmed single
    # location. Bowl of hot chilli, a confirmed menu item.
    "ROSIE DUNN": 1075,
    # Midtown Irish bar (148 West 51st Street); confirmed single
    # location. Caesar salad, a confirmed menu item.
    "ROSIE O'GRADY'S": 1395,
    # LES Mexican restaurant (29 East 2nd Street, Marc Meyer group, not
    # a duplicated "Rosie's" brand); confirmed single location.
    # Picadillo taco, a confirmed menu item.
    "ROSIE'S": 400,
    # UWS pizzeria (1385 Broadway); confirmed single location. Plain
    # cheese slice, a confirmed menu item.
    "ROSIE'S KOSHER PIZZA": 415,
    # East Village bar (127 East 7th Street); confirmed single
    # location. Empanadas (2), a confirmed menu item.
    "ROSSO BAR": 1875,
    # UES Mexican restaurant (1907 Lexington Avenue); confirmed single
    # location. Pescuezos de pollo (chicken neck, 5pc), a confirmed menu
    # item.
    "ROSTICERIA Y TORTILLERIA LUPITA": 800,
    # UWS Indian food cart/stand (992 Amsterdam Avenue); confirmed
    # single location. Masala unda frankie, a confirmed menu item.
    "ROTI ROLL / SUITE": 400,
    # Time Out Market Union Square stall (124 East 14th Street);
    # confirmed single location, no other locations found. Weekday
    # lunch special (roasted chicken sandwich), a confirmed menu item.
    "ROTISSERIE HAUS": 1400,
    # FiDi BBQ restaurant (Route 66 Smokehouse, 79 Pearl Street);
    # confirmed single location. Hand-cut fries, a confirmed menu item.
    "ROUTE 66 AMERICAN BBQ": 600,
    # Midtown steakhouse (1 East 35th Street); confirmed single
    # location. Mixed green salad, a confirmed menu item.
    "ROYAL 35 STEAK HOUSE": 1800,
    # UWS coffee shop (2263 Broadway); confirmed single location. Green
    # ice tea, a confirmed menu item.
    "ROYAL COFFEE": 375,
    # Chinatown seafood restaurant (103 Mott Street, Royal Seafood
    # Restaurant); confirmed single location. Shrimp dumpling, a
    # confirmed menu item.
    "ROYAL SEAFOOD CAFE": 600,
    # LES bar (Royale, 157 Avenue C); confirmed single location. "The
    # Royale" burger, a confirmed menu item.
    "ROYALE": 750,
    # Hell's Kitchen bar/venue (244 West 54th Street); not connected to
    # the Chicago-based "RPM Italian/Steak" restaurant group despite the
    # name similarity; confirmed single location. Dumplings (pork or
    # veggie), a confirmed menu item.
    "RPM UNDERGROUND": 1000,
    # Hard Rock Hotel NY rooftop bar (RT60 Rooftop, 159 West 48th
    # Street); confirmed single location. Queso cheesecake, a confirmed
    # menu item.
    "RT 60": 1800,
    # Hell's Kitchen bar (627 9th Avenue); confirmed single location.
    # Rudy's Blonde draft beer, the cheapest confirmable price point, a
    # confirmed menu item.
    "RUDY'S BAR & GRILL": 250,
    # East Village wine bar (125 East 7th Street); confirmed single
    # location. Pickles & olives, a confirmed menu item.
    "RUFFIAN WINE BAR": 800,
    # LES bar (54 Eldridge Street); confirmed single location. Cold
    # brew, a confirmed menu item.
    "RULE 257": 625,
    # Hell's Kitchen bar (933 8th Avenue); confirmed single location.
    # Soup du jour, a confirmed menu item.
    "RUMOURS": 595,
    # LES nightclub (249 Eldridge Street); confirmed single location.
    # Water, the cheapest confirmable priced item (no food menu found).
    "RUMPUS ROOM": 500,
    # Midtown Russian restaurant (256 West 52nd Street); confirmed
    # single location. Pirozhok, a confirmed menu item.
    "RUSSIAN SAMOVAR": 800,
    # Midtown Russian restaurant/bar (265 West 52nd Street); confirmed
    # single location. Assorted pirozhki, a confirmed menu item.
    "RUSSIAN VODKA ROOM": 850,
    # Inwood sandwich shop (255 Dyckman Street); confirmed single
    # location. Thai crispy chicken sandwich, a confirmed menu item.
    "RUSTICO CRAFT SANDWICHES": 1199,
    # FiDi Irish pub (28 Cliff Street); confirmed single location. Soup
    # of the day, a confirmed menu item.
    "RYAN MAGUIRE'S": 895,
    # UES Irish bar (350 East 85th Street); confirmed single location.
    # "The Stoney" (shepherd's pie), a confirmed menu item.
    "RYAN'S DAUGHTER": 1000,
    # East Village restaurant (309 East 5th Street); confirmed single
    # location. Weekday lunch menu, a confirmed menu item.
    "RYNN": 1500,
    # Park Slope-adjacent-sounding but Manhattan sandwich shop (174 5th
    # Avenue, dba Eisenberg's Sandwich Shop); confirmed single location.
    # Pickles side, a confirmed menu item.
    "S & P LUNCH": 500,
    # Chinatown cafe (85 Eldridge Street); confirmed single location.
    # Toast with butter, a confirmed menu item.
    "S. WAN CAFE": 100,
    # Midtown restaurant (241 West 51st Street); confirmed single
    # location. Naan, a confirmed menu item.
    "SAAR": 500,
    # Flatiron Thai restaurant (432 Park Avenue South); confirmed single
    # location. Thung tong, a confirmed menu item.
    "SABAI": 1400,
    # UES restaurant (1330 3rd Avenue); confirmed single location.
    # Smoked trout, a confirmed menu item.
    "SABLE'S": 1400,
    # Inwood restaurant (143 Sherman Avenue); confirmed single location.
    # Garlic mashed potato, a confirmed menu item.
    "SABOR TROPICAL": 400,
    # Hell's Kitchen pizzeria (819 9th Avenue); confirmed single
    # location. Garlic knots, a confirmed menu item.
    "SACCO PIZZA": 100,
    # UES restaurant (713 2nd Avenue); confirmed single location. Miso
    # soup, a confirmed menu item.
    "SACHI ASIAN BISTRO I": 300,
    # Seaport bakery (19 Fulton Street); confirmed single location.
    # Housemade sourdough, a confirmed menu item.
    "SADIE'S": 500,
    # Washington Heights restaurant (55 Saint Nicholas Avenue); confirmed
    # single location. Sambusa, a confirmed menu item.
    "SAFARI": 1050,
    # Flatiron restaurant (4 West 22nd Street); confirmed single
    # location. Calamari, a confirmed menu item.
    "SAGAPONACK": 1500,
    # Washington Heights restaurant (829 West 181st Street); confirmed
    # single location. Extra bread, the cheapest confirmable price
    # point, a confirmed menu item.
    "SAGGIO": 200,
    # East Village Middle Eastern restaurant (184 1st Avenue); confirmed
    # single location. Feta cheese pie, a confirmed menu item.
    "SAHARA EAST": 695,
    # UES Turkish restaurant (513 2nd Avenue); confirmed single
    # location. Hummus, a confirmed menu item.
    "SAHARA'S TURKISH CUISINE": 1195,
    # Murray Hill restaurant (104 Lexington Avenue); confirmed single
    # location. Raita, a confirmed menu item.
    "SAHIB": 620,
    # Murray Hill coffee shop (108 East 31st Street); confirmed single
    # location. Americano, a confirmed menu item.
    "SAHOLA COFFEE SHOP": 455,
    # Theater District Thai restaurant (SaiTong Thai, 244 West 48th
    # Street); confirmed single location. Pad Thai, a confirmed menu
    # item.
    "SAI TONG": 1800,
    # LES Vietnamese restaurant (172 Orchard Street); confirmed single
    # location. Water spinach, a confirmed menu item.
    "SAIGON SOCIAL": 1400,
    # LES Vietnamese sandwich shop (369 Broome Street); confirmed single
    # location, distinct from the already-priced "Saigon Shack" chain.
    # Shrimp summer rolls, a confirmed menu item.
    "SAIGON VIETNAMESE SANDWICH DELI": 1000,
    # UWS Vietnamese restaurant (935 Columbus Avenue); confirmed single
    # location. Grilled lemongrass pork shoulder banh mi, a confirmed
    # menu item.
    "SAIGUETTE": 1200,
    # Harlem Senegalese restaurant (381 Lenox Avenue); confirmed single
    # location. Shawarma, a confirmed menu item.
    "SAINT LOUIS KEUR YAYOU DARA": 1200,
    # Hell's Kitchen lounge (626B 10th Avenue); confirmed single
    # location. "Saint Wings," a confirmed menu item.
    "SAINT RESTO-LOUNGE": 2600,
    # West Village restaurant (340 Bleecker Street); confirmed single
    # location. Olive oil cake, a confirmed menu item.
    "SAINT THEO'S": 1600,
    # Murray Hill Japanese restaurant (Sakagura, 211 East 43rd Street,
    # DOHMH-listed with a "kiosk" suffix); confirmed single NYC
    # location (identically-named restaurants abroad share no common
    # ownership). Miso soup, a confirmed menu item.
    "SAKAGURA, KIOSK": 300,
    # FiDi sushi/poke restaurant (47 Broadway); confirmed single
    # location. "Wall Street Roll" (signature roll), a confirmed menu
    # item.
    "SAKARA SUSHI & POKE (STD 5)": 1700,
    # East Village sake bar (opened 1993, 240 East 9th Street);
    # confirmed single location. Lychee fruit bowl, a confirmed menu
    # item.
    "SAKE BAR DECIBEL": 500,
    # East Village sake bar (since 2004, 202 East 7th Street); confirmed
    # single location. Miso soup, a confirmed menu item.
    "SAKE BAR SATSKO": 350,
    # Chinatown restaurant (273 Mott Street); confirmed single
    # location. Fish cake, a confirmed menu item.
    "SAKURA SUSHI AND THAI": 825,
    # UWS pizzeria (since 1959, 2671 Broadway); confirmed single
    # location. A soda, the cheapest confirmable price point, a
    # confirmed menu item.
    "SAL & CARMINE PIZZA": 95,
    # UWS Thai restaurant (307 Amsterdam Avenue); confirmed single
    # location. Papaya salad, a confirmed menu item.
    "SALA THAI": 1400,
    # LES market stall (Essex Market, 88 Essex Street); confirmed
    # single location. Build-your-own bowl/wrap, a confirmed menu item.
    "SALAD DON": 1100,
    # West Village restaurant (104 W. 13th Street); confirmed single
    # location. Lentil soup, a confirmed menu item.
    "SALAM": 500,
    # Chelsea restaurant (136 9th Avenue); confirmed single location.
    # Pan tumaca, a confirmed menu item.
    "SALINAS": 1400,
    # East Village restaurant (351 East 12th Street); confirmed single
    # location. Lentil soup, a confirmed menu item.
    "SALMA": 950,
    # NoHo restaurant (177 Lafayette Street); confirmed single
    # location. Edamame, a confirmed menu item.
    "SALMON NOODLE 3.0": 500,
    # Garment District restaurant (139 West 33rd Street); confirmed
    # single location. Naan, a confirmed menu item.
    "SALT AND PEPPER RESTAURANT & CAFE": 150,
    # West Village restaurant (280 Bleecker Street); confirmed single
    # location. A soda, the cheapest confirmable price point, a
    # confirmed menu item.
    "SALT HANK'S": 500,
    # Chelsea Italian deli/restaurant combo (378 8th Avenue); confirmed
    # single location (the "Birricchino" sister concept named in the
    # same DOHMH row is a separate address under the same owners, not a
    # repeat of this location). Italian combo sandwich, a confirmed
    # menu item.
    "SALUMERIA BEILLESE, BIRICCHINO REST": 1100,
    # FiDi Chinese BBQ restaurant (88 Fulton Street); confirmed single
    # location. "One Meat Over Rice," a confirmed menu item.
    "SAM PING'S CHINESE BBQ": 899,
    # UES Korean restaurant (517 2nd Avenue); confirmed single
    # location. Korean fried chicken, a confirmed menu item.
    "SAM SUNNY": 1500,
    # Little Italy deli (30 Mulberry Street); confirmed single
    # location. Breakfast Special B4 (2 eggs, turkey bacon & cheese on
    # a roll), a confirmed menu item.
    "SAM'S DELI": 325,
    # LES dessert shop (37B Orchard Street); confirmed single location.
    # Fried Oreos (6), a confirmed menu item.
    "SAM'S FRIED ICE CREAM": 500,
    # Murray Hill restaurant (132 East 39th Street); confirmed single
    # location. Stracciatella soup, a confirmed menu item.
    "SAM'S PLACE": 1000,
    # Theater District pizzeria (370 West 51st Street); confirmed
    # single location. "Corn to be Wild" pizza, a confirmed menu item.
    "SAMA'ZA": 2400,
    # LES Middle Eastern restaurant (190 Orchard Street); confirmed
    # single location. Muhammara dip, a confirmed menu item.
    "SAMI & SUSU": 1000,
    # LES Romanian steakhouse (112 Stanton Street); confirmed single
    # location. A small Romanian appetizer (chopped liver/kishka), a
    # confirmed menu item.
    "SAMMY'S ROUMANIAN STEAKHOUSE": 695,
    # East Harlem pizzeria (150 East 116th Street); confirmed single
    # location. A slice of pizza, a confirmed menu item.
    "SAMS FAMOUS PIZZA": 385,
    # Hell's Kitchen Thai restaurant (480 9th Avenue); confirmed single
    # location. Lunch-special Pad Thai, a confirmed menu item.
    "SAMSAEN RESTAURANT": 1700,
    # LES bar (247 Eldridge Street); confirmed single location. A
    # margarita, the cheapest confirmable price point, a confirmed menu
    # item.
    "SAN ANTONIOS": 800,
    # SoHo Italian restaurant (90 Thompson Street); confirmed single
    # location. "Biscotti San Carlo," a confirmed menu item.
    "SAN CARLO OSTERIA PIEMONTE": 1200,
    # Midtown Italian restaurant (18 East 54th Street); confirmed
    # single location. Fegatini di pollo (chicken livers), a confirmed
    # menu item.
    "SAN PIETRO": 3400,
    # Grand Central Terminal food stall (89 East 42nd Street); confirmed
    # single location. Brown sugar bubble tea, a confirmed menu item.
    "SAN WEI": 699,
    # Hilton Fashion District rooftop restaurant (152 West 26th
    # Street); confirmed single location (a same-hotel sister concept
    # under a different name is a separate brand, not a repeat).
    # Traditional margherita pinsa pizza, a confirmed menu item.
    "SANDBAR ROOFTOP": 1400,
    # UES Italian restaurant (322 East 86th Street); confirmed single
    # location. Suppli, a confirmed menu item.
    "SANDRO'S": 1800,
    # East Village restaurant (167 1st Avenue); confirmed single
    # location. Tornado potato, a confirmed menu item.
    "SANKU MAOTS'AI": 595,
    # UWS Mexican restaurant (40+ years, 73 West 71st Street); confirmed
    # single location. Esquites, a confirmed menu item.
    "SANTA FE": 1100,
    # Greenwich Village udon restaurant (31 West 4th Street); confirmed
    # single location. Kake udon (base price), a confirmed menu item.
    "SANUKI UDON": 695,
    # Chelsea omakase restaurant (228 West 18th Street); confirmed
    # single location. Omakase prix fixe, the only pricing format
    # offered, a confirmed menu item.
    "SANYUU WEST": 8700,
    # East Village Vietnamese restaurant (203 1st Avenue); confirmed
    # single location. Pho ga, a confirmed menu item.
    "SAO MAI": 900,
    # Batch 111 (2026-11-11): "SAO MAI" through "SHAXIAN SNACKS." "SAPERAVI"
    # (3 Manhattan rows under the exact same name) and "SASABUNE EXPRESS NEW
    # YORK" (a confirmed second Manhattan location, "Sasabune," at 401 East
    # 73rd Street, under a differently-worded name not in this dataset --
    # the same "real chain invisible to the DB" pattern as Rai Rai Ken/Mee
    # Noodle Shop in earlier batches) were both researched but excluded as
    # confirmed multi-Manhattan-location chains, not added below.
    #
    # Thai restaurant (240 West 14th Street); confirmed single location.
    # Thai iced tea/coffee, a confirmed menu item.
    "SAPPE": 800,
    # UWS Japanese restaurant (2888 Broadway); confirmed single location.
    # Takoyaki, a confirmed menu item.
    "SAPPS UWS": 1200,
    # Mediterranean coffee shop (330 West 38th Street); confirmed single
    # location. Hot coffee (the plain, non-combo price), a confirmed menu
    # item.
    "SARANDA CAFE": 400,
    # Kosher-style deli/diner (548 3rd Avenue); confirmed single location.
    # French fries, the cheapest confirmed menu item (no items under $9).
    "SARGE'S": 995,
    # East Village mac-and-cheese restaurant (197 1st Avenue), full DOHMH
    # name for the business branded "S'MAC"; confirmed single location (a
    # former second, Macy's-based outpost has since closed). Nosh-size mac
    # and cheese, a confirmed menu item.
    "SARITA'S MAC & CHEESE": 625,
    # Food-court Japanese counter (77 Chambers Street); a national
    # food-court-chain format, but only one active Manhattan location
    # found. California roll, a confirmed menu item.
    "SARKU JAPAN": 849,
    # Midtown East sushi spot (223 East 74th Street); confirmed single
    # location (no "Sashimi Express" sibling found in this dataset or on
    # the web, despite the "II" in its name). Bubble tea, a confirmed menu
    # item.
    "SASHIMI EXPRESS II": 450,
    # Himalayan/Indian restaurant (216 3rd Avenue); confirmed single
    # location. Lentil soup, a confirmed menu item.
    "SATHI": 699,
    # Thai restaurant (45 West 39th Street); confirmed single location.
    # Fried tofu with sweet chili sauce, a confirmed menu item.
    "SAWAAN THAI": 1400,
    # UES Italian restaurant (201 East 61st Street); confirmed single
    # location. Calamari alla griglia, a confirmed menu item.
    "SCALINATELLA": 1650,
    # Irish pub (508 9th Avenue); confirmed single location. Irish meatloaf
    # dinner, the cheapest confirmed menu item.
    "SCALLYWAG'S IRISH PUB & REST": 1900,
    # East Village restaurant, the NYC sibling of a Barcelona bar; confirmed
    # single NYC location (97 1st Avenue). Crushed potatoes, a confirmed
    # menu item.
    "SCHMUCK": 1700,
    # Hell's Kitchen sports bar (639 10th Avenue); confirmed single
    # location. Announced it will close permanently on November 29, 2026,
    # per press coverage -- still open as of this pricing, so included;
    # worth a status check on any future reseed. Wings, a confirmed menu
    # item.
    "SCRUFFY DUFFY'S": 1600,
    # Mediterranean restaurant (1123 1st Avenue); confirmed single
    # location. Spanakopita, a confirmed menu item.
    "SEA SALT": 1400,
    # UES cafe (1685 1st Avenue); confirmed single location. Croissant, a
    # confirmed menu item.
    "Sebastian's Cafe & Creamery": 300,
    # 6-seat East Village omakase counter (199 East 3rd Street); confirmed
    # single location. Omakase tasting menu, its only pricing format
    # (same precedent as Muje, Mitani New York, Mori).
    "SECCHU YOKOTA": 14500,
    # Times Square pizzeria (1627 Broadway); confirmed single location.
    # Mozzarella fritto, a confirmed menu item.
    "SEE NO EVIL PIZZA": 1600,
    # Washington Heights cafe (408 Fort Washington Avenue); confirmed
    # single location. Hot tea, a confirmed menu item.
    "SEE SHARP CAFE": 275,
    # UES pub, "The Sefton" (1373 1st Avenue); confirmed single location.
    # Chicken tacos, a confirmed menu item.
    "SEFTON": 1400,
    # Hell's Kitchen restaurant (465 West 51st Street); confirmed single
    # location. Papas fritas, a confirmed menu item.
    "SEGUIDILLA DOMINICAN BISTRO": 450,
    # Garment District restaurant (158 West 38th Street); confirmed single
    # location. Edamame dumplings (6pc), a confirmed menu item.
    "SEI LESS": 1600,
    # Tiny SoHo omakase counter (96 West Houston Street); confirmed single
    # location. Omakase tasting menu, its only pricing format (same
    # precedent as Secchu Yokota above).
    "SEKAI OMAKASE": 10800,
    # UWS Italian restaurant (164 West 75th Street); confirmed single
    # location. Whipped ricotta bruschetta, a confirmed menu item.
    "SEMPRE OGGI": 1800,
    # Vegan Vietnamese restaurant (150 East Broadway); confirmed single
    # location. Vietnamese-coriander chili tofu, a confirmed menu item.
    "SEN SAIGON": 700,
    # Nikkei restaurant (28 West 44th Street); confirmed single location.
    # Miso soup, a confirmed menu item.
    "SEN SAKANA": 1000,
    # Sushi restaurant (876 6th Avenue); confirmed single location.
    # Nigiri (sea bream/ocean trout), a confirmed menu item.
    "SENDO": 440,
    # FiDi ramen shop (100 Pearl Street); confirmed single location.
    # Takoyaki, a confirmed menu item.
    "SENSHI RAMEN": 800,
    # Vegan Mexican restaurant (37 West 19th Street); confirmed single
    # location. Birria tacos, the cheapest confirmed menu item (no items
    # under $20).
    "SENTIR": 2700,
    # Korean restaurant (55 West 27th Street); confirmed single location.
    # Crispy mushrooms/Seoul sliders, a confirmed menu item.
    "SEOUL BAP": 1700,
    # Korean restaurant/bar (20 West 33rd Street); confirmed single
    # location. Mala pork sliders, a confirmed menu item.
    "SEOUL SALON": 1400,
    # Korean dessert cafe (308 5th Avenue); confirmed single location.
    # Gaesung yak-gwa, the cheapest confirmed menu item.
    "SEOUL SWEETS": 355,
    # Wine bar (1268 2nd Avenue); confirmed single location. Caesar
    # salad, the cheapest confirmed menu item.
    "SERENA'S": 1700,
    # Rooftop restaurant inside Eataly Flatiron (200 5th Avenue); Eataly
    # itself is multi-city, but this specific rooftop concept is
    # Flatiron-only. Fried potatoes, a confirmed menu item.
    "SERRA BY BIRRERIA (EATALY)": 900,
    # UES Italian restaurant (969 Lexington Avenue); confirmed single
    # location. Salad (rucola/chicory/beet), the cheapest confirmed menu
    # category.
    "SETTE MEZZO": 1650,
    # Hudson Square cafe (175 Varick Street); confirmed single location.
    # Cappuccino/iced americano, a confirmed menu item.
    "SEVEN GRAMS CAFFE": 649,
    # Gramercy sports bar (293 3rd Avenue); confirmed single location.
    # French toast, a confirmed menu item.
    "SEVEN SINS": 1800,
    # West Village Spanish restaurant, one of the city's oldest; confirmed
    # single location (62 Charles Street). Croquetas, a confirmed menu
    # item.
    "SEVILLA": 1375,
    # UES Italian restaurant (1402 Lexington Avenue); confirmed single
    # location. Dessert (pumpkin cheesecake/tiramisu), the cheapest
    # confirmed menu item.
    "SFOGLIA RESTAURANT": 1854,
    # Batch 112, carried over from batch 111 (not reached before that
    # batch's web-search budget ran out). Chinatown omakase-only counter
    # (115 Division Street); confirmed single location, no second Mayumon
    # found. "Classic Course," its only price point.
    "SHABU SHABU MAYUMON": 10800,
    # Batch 112 carryover. East Village shabu-shabu restaurant (216 East
    # 10th Street); confirmed single location (no Astoria/other-borough
    # branch found). Bibim bap/roasted duck, the cheapest confirmed menu
    # items.
    "SHABU TATSU": 1300,
    # Batch 112 carryover. West Village cafe ("Shade Bar Crepes," 241
    # Sullivan Street); confirmed single location. Grilled sandwich, the
    # cheapest confirmed menu item.
    "SHADE": 900,
    # Batch 112 carryover. Union Square Irish pub, open 30+ years at this
    # address (125 East 15th Street); confirmed single location. Chili/
    # French onion soup, the cheapest confirmed menu items.
    "SHADES OF GREEN": 900,
    # Batch 112 carryover. Chelsea sports bar (151 8th Avenue); confirmed
    # single location. Buffalo wings, the cheapest confirmed menu item
    # with a sourced price (smaller plates exist but no $ figure found).
    "SHAFFER'S": 1700,
    # UES cocktail bar/restaurant (1113 1st Avenue); confirmed single
    # location. Guacamole, a confirmed menu item.
    "SHAKEN NOT STIRRED": 1400,
    # Chinatown dumpling counter (106 Mosco Street); DOHMH's registered
    # name for the storefront universally known and operated as "Fried
    # Dumpling" (same address, no competing DB row under either name).
    # Pork fried dumplings, 13 for $5, a confirmed menu item.
    "SHAN DONG DUMPLING": 500,
    # Chinatown restaurant (21 Mott Street); confirmed single location.
    # Scallion pancakes, a confirmed menu item.
    "SHANGHAI 21": 800,
    # UES restaurant, storefront branded simply "Shanghai" (1388 2nd
    # Avenue); confirmed single location. Spring rolls/wonton soup, the
    # cheapest confirmed menu item.
    "SHANGHAI CHINESE RESTAURANT": 150,
    # UWS restaurant, "Shanghai Dumplings Fusion," opened 2025 (158 West
    # 72nd Street); confirmed single location. Scallion pancake, a
    # confirmed menu item.
    "SHANGHAI DUMPLINGS": 825,
    # Koreatown restaurant (30 West 32nd Street); confirmed single
    # location. Kimchi, the cheapest confirmed menu item.
    "SHANGHAI MONG": 500,
    # Shanghainese restaurant (273 West 38th Street); confirmed single
    # location. Scallion pancake with beef brisket, a confirmed menu item.
    "SHANGHAI TIME": 1195,
    # Chinese fast-food counter (94 East Broadway); a China-origin
    # franchise with Queens/Brooklyn locations too, but only one active
    # Manhattan location found. Peanut butter rice noodle, a confirmed
    # menu item.
    "SHAXIAN SNACKS": 450,
    # Batch 112. SoHo omakase counter (71 West Houston Street); confirmed
    # single location. 12-course omakase, its only price point.
    "SHIKI OMAKASE": 6500,
    # Midtown East sushi spot (226 East 51st Street); confirmed single
    # location -- site notes it succeeded a different-named predecessor
    # ("Ooki Sushi"), not a second active Shima Sushi. Tuna roll, the
    # cheapest confirmed menu item.
    "SHIMA SUSHI": 800,
    # West Village omakase counter (44 Greenwich Avenue); confirmed
    # single location -- press notes sister restaurants under different
    # brand names ("Sushi YOLO NYC," "Takumi Sushi"), not a second Shin
    # Takumi. 12-course omakase, its only price point.
    "SHIN TAKUMI": 5800,
    # UWS sushi spot (218 West 72nd Street); confirmed single location.
    # Spicy tuna mayo rice ball, the cheapest confirmed menu item.
    "SHINBASHI 72": 500,
    # Midtown ramen shop (58 West 56th Street); confirmed single location
    # found this batch (a common name pattern worth re-checking in a
    # future batch). Appetizer (age-dashi tofu/seaweed salad), the
    # cheapest confirmed menu item -- the ramen itself starts at $19.25.
    "SHINJUKU RAMEN": 850,
    # Murray Hill omakase counter (121 Madison Avenue); confirmed single
    # location, explicitly checked against the similarly-named Shinzo
    # Omakase (also this batch) and confirmed unrelated. 15-piece
    # omakase, its only price point.
    "SHINPI OMAKASE": 13900,
    # Bowery restaurant (44 Bowery); confirmed single location. Edamame/
    # miso soup, the cheapest confirmed menu items.
    "SHINSEN": 500,
    # East Village omakase counter (89 East 2nd Street); confirmed single
    # location -- an unrelated same-named restaurant in Singapore has
    # different, unaffiliated ownership. 13-piece omakase, its only price
    # point.
    "SHINZO OMAKASE": 6900,
    # Chelsea Persian restaurant ("Shiraz Kitchen & Wine Bar," 111 West
    # 17th Street); confirmed single location. Feta stuffed dates, the
    # cheapest confirmed menu item.
    "SHIRAZ KITCHEN": 1600,
    # West Village Ukrainian takeout spot (120 Christopher Street);
    # confirmed single location. Marinated tomatoes, the cheapest
    # confirmed menu item.
    "SHO TSE": 799,
    # Union Square hot pot restaurant (22 East 13th Street), DOHMH's
    # name for the "Xiaolongkan" international chain. Its other US
    # locations (Queens, NJ, TX, IL, NV) are all outside Manhattan, so
    # per this project's Manhattan-only-scope convention (Mastro's
    # Steakhouse, Maxi's Noodle 3) a single Manhattan presence doesn't
    # disqualify it. Handmade noodle, the cheapest confirmed menu item.
    "SHOO LOONG KAN": 599,
    # West Village plant-based Mediterranean restaurant (41 Greenwich
    # Avenue); confirmed single location. House bread, the cheapest
    # confirmed menu item.
    "SHOSH": 800,
    # Hell's Kitchen izakaya ("Showa Era Izakaya," 767 9th Avenue);
    # confirmed single location. Shishito pepper, the cheapest confirmed
    # menu item.
    "SHOWA ERA": 1000,
    # Harlem combined listing for two co-located, same-owner concepts --
    # Yatenga (French bistro) and Shrine (adjoining live-music venue/bar)
    # sharing one address (2269 7th Avenue); confirmed single location,
    # not multiple locations of one brand. Yatenga's 4-course prix fixe,
    # its lowest confirmed price point.
    "SHRINE / YATENGA": 2200,
    # Chelsea cafe inside a fitness facility ("Gym U," 213 West 23rd
    # Street per DOHMH -- some online sources list 215, close enough to
    # be normal address-record variance, not a different business);
    # confirmed single location, open to non-members via online
    # ordering. Acai bowl, the cheapest confirmed menu item.
    "SHRUMZ CAFE": 1100,
    # Cash-only Fujianese spot on Grand Street (295 Grand Street);
    # confirmed single location. Its famous $3 peanut noodles, the
    # cheapest confirmed menu item.
    "SHU JIAO FU ZHOU": 300,
    # West Village restaurant (38 MacDougal Street); confirmed single
    # location -- same ownership group (The Bowery Group, chef Ayesha
    # Nurdjaja) as sibling concept Shukette (230 9th Avenue), but a
    # different brand name, not a duplicate location. Whipped feta/house
    # labne/taramasalata, the cheapest confirmed menu items.
    "SHUKA": 1200,
    # Murray Hill ramen shop (517 3rd Avenue); confirmed single location.
    # Tebasaki (fried chicken wing), the cheapest confirmed menu item --
    # the ramen itself starts at $20.00.
    "SHUYA": 800,
    # Bakery/pizza sister concepts sharing one Tribeca address (94
    # Greenwich Street); confirmed single location for each, same
    # co-located-sibling pattern as Shrine/Yatenga. Pan au chocolat (the
    # bakery side), the cheapest confirmed item.
    "SIENA BAKEHOUSE / SIENA PIZZA": 600,
    # Upper East Side Italian spot (1580 3rd Avenue); confirmed single
    # location. Arancini (4 pc), the cheapest confirmed menu item.
    "SIENA CAFE": 1300,
    # Chinatown spot (30 Mott Street); confirmed single location. Spring
    # roll, the cheapest confirmed menu item.
    "SILK ROAD CAFE": 275,
    # Washington Heights Chinese takeout spot (3438 Broadway); confirmed
    # single location. Wonton soup, the cheapest confirmed menu item.
    "SILVER PALACE": 199,
    # Long-running Hamilton Heights Chinese takeout spot (1430 Saint
    # Nicholas Avenue); confirmed single location. The DB's duplicate
    # "SILVER PAPLACE CHINESE FOOD" row at the same address is the same
    # physical restaurant under a misspelled second DOHMH registration
    # (same phone number, matching "silverpalacechinesefood.com" domain)
    # -- priced once here, not twice. Won ton soup, the cheapest
    # confirmed menu item.
    "SILVER PALACE CHINESE RESTAURANT": 199,
    # Upper East Side burger spot (311 East 76th Street); confirmed
    # single location. Fries, the cheapest confirmed menu item -- the
    # burgers themselves start at $12.99.
    "SIN CITY BURGER": 500,
    # East Village spot opened 2026 (15 Avenue A); confirmed single
    # location. Kaya toast, the cheapest confirmed menu item.
    "SINGAPORE SOCIAL": 810,
    # Speakeasy-style bar/restaurant above 17 East 13th Street; confirmed
    # single location. Money bag (2 fried wontons), the cheapest
    # confirmed menu item.
    "SINGLISH": 1400,
    # Kosher Upper East Side spot opened Dec 2023 (1599 York Avenue);
    # confirmed single location. Falafel in pita, the cheapest confirmed
    # menu item.
    "SIP & SIZZLE": 1599,
    # Midtown cafe near Central Park South (41 West 58th Street);
    # confirmed single location. Egg and cheese, the cheapest confirmed
    # menu item.
    "SIP + CO": 848,
    # Theater District spot (795 8th Avenue); confirmed single location.
    # Margherita flatbread, the cheapest confirmed menu item.
    "SIR HENRYS": 1700,
    # East Harlem Caribbean spot since 1995, also seen as "Sister's
    # Cuisine" (1931 Madison Avenue); confirmed single location. Cod
    # fish cake (a la carte), the cheapest confirmed menu item.
    "SISTERS": 200,
    # Washington Heights Thai spot (3609 Broadway); confirmed single
    # location. Tom yum soup, the cheapest confirmed menu item.
    "SITA THAI RESTAURANT": 795,
    # Four co-located concepts inside the Park South Hotel (125 East
    # 27th Street), same hospitality group; confirmed single location
    # for the group at this address, same co-located-sibling pattern as
    # Shrine/Yatenga. Hummus (Skewr's mezze), the cheapest confirmed
    # menu item.
    "SKEWR / BREWR / STONE & SOIL / ROSEHILL ROOFTOP": 1000,
    # Lower East Side wine bar (76 Orchard Street); confirmed single
    # location. Sourdough bread, the cheapest confirmed menu item.
    "SKIN CONTACT": 700,
    # FiDi rooftop spot at the Elevated Acre (55 Water Street); confirmed
    # single location. Creme brulee, the cheapest confirmed food item --
    # no appetizer under $16.00 was found.
    "SKY55 BAR AND GRILL": 1000,
    # Hell's Kitchen diner since 1996 (402 West 34th Street); confirmed
    # single location. Matzoh ball soup, the cheapest confirmed menu
    # item.
    "SKYLIGHT DINER": 695,
    # Murray Hill pub since 2006 (8 East 36th Street); confirmed single
    # location. Potato skins, the cheapest confirmed menu item.
    "SLATTERY'S MIDTOWN PUB": 1395,
    # Independently-named pizzeria (700 3rd Avenue) -- not the nationwide
    # "Slice" ordering platform, just a single pizzeria that happens to
    # share the word; confirmed single location. Plain cheese slice, the
    # cheapest confirmed menu item.
    "SLICE PIZZA": 200,
    # West Village pizzeria (30 Carmine Street); confirmed single
    # location. Slice, the cheapest confirmed menu item -- full pies run
    # $31.00-$48.00.
    "SLICEHAUS PIZZERIA": 600,
    # West Village smash-burger counter (63 8th Avenue); confirmed
    # single location. "The Classic" single smash burger, the cheapest
    # confirmed menu item.
    "SMACKING BURGER": 649,
    # Food-hall stall inside Olly Olly Market (601 West 26th Street);
    # confirmed single location. Cheeseburger, the cheapest confirmed
    # menu item.
    "SMILE BURGER": 899,
    # Lower East Side cafe (138 Ludlow Street); confirmed single
    # location. Classic butter croissant, the cheapest confirmed menu
    # item.
    "SMILEY COFFEE": 600,
    # East Village spot (414 East 9th Street); confirmed single
    # location, Michelin-listed. Bean & shrimp, the cheapest confirmed
    # main.
    "SMITHEREENS": 2400,
    # Chelsea gastropub (138 West 25th Street); confirmed single
    # location. Classic burger, the cheapest confirmed menu item.
    "SMITHFIELD HALL": 1700,
    # Upper West Side jazz club/supper club (2751 Broadway); confirmed
    # single physical venue -- the DB's "SMOKE" row at the same address
    # is the same venue under a shorter second DOHMH registration, not a
    # separate business, so it's priced once here under this name only.
    # Slow roasted pork belly, the cheapest confirmed appetizer.
    "SMOKE JAZZ & SUPPER CLUB": 1800,
    # Bleecker Street cafe (197 Bleecker Street), also seen as "So Good
    # Coffee"; confirmed single location. Egg and cheese on a house-made
    # English muffin, the cheapest confirmed menu item.
    "SO GOOD": 600,
    # East Village soba spot since 1998 (229 East 9th Street); confirmed
    # single location, Michelin Bib Gourmand. Zaru (cold soba), the
    # cheapest confirmed menu item.
    "SOBAYA": 1500,
    # Hotel bistro inside the Sofitel New York (45 West 44th Street);
    # confirmed single location -- a property-specific restaurant, not a
    # chain. S45 burger, the cheapest confirmed menu item.
    "SOCIAL 45": 3600,
    # Flatiron billiards bar (10 East 21st Street); confirmed single
    # location. Churros, the cheapest confirmed food item.
    "SOCIETY BILLARDS & BAR": 1000,
    # Cafe inside the Walker Hotel (52 West 13th Street); confirmed
    # single location. Chickpea fries, the cheapest confirmed standalone
    # food item.
    "SOCIETY CAFE": 1300,
    # East Village restaurant, part of the Overthrow Hospitality group
    # (relocated from 155 to 95 Avenue B, same single business, not a
    # second location); confirmed single location. Mezze maniche (vegan
    # pasta), the cheapest confirmed menu item.
    "SODA CLUB": 1800,
    # Family-owned pizzeria since the 1950s (989 1st Avenue); confirmed
    # single location. "Red" round pizza, the cheapest confirmed whole
    # pie.
    "SOFIA PIZZA SHOPPE": 2500,
    # Wine bar since 2009 (242 East 50th Street); confirmed single
    # location. Margherita pizza, the cheapest confirmed menu item.
    "SOFIA WINE BAR": 2200,
    # Little Italy restaurant (143 Mulberry Street); confirmed single
    # location -- the owner's other, unrelated past restaurant has since
    # closed. Margherita pizza, the cheapest confirmed menu item.
    "SOFIA'S OF LITTLE ITALY": 1600,
    # Harlem restaurant inside Riverbank State Park since 2007 (679
    # Riverside Drive); confirmed single location. Pernil, the cheapest
    # confirmed menu item.
    "SOFRITO": 2200,
    # SoHo lounge/bar, successor to Circa Tabac (32 Watts Street);
    # confirmed single location. Flatbread pizza (mozzarella/pink vodka
    # sauce), the cheapest confirmed food item.
    "SOHO CIGAR BAR": 1700,
    # Diner inside the Soho Grand Hotel (320 West Broadway); confirmed
    # single location. Buttermilk pancakes, the cheapest confirmed menu
    # item.
    "SOHO DINER": 2100,
    # SoHo bar (201/203 Spring Street, same address, normal variance);
    # confirmed single location -- unrelated to the global "Soho House"
    # private-club chain despite the similar name. Sliders (3 pc), the
    # cheapest confirmed food item.
    "SOHO ROOM": 1495,
    # SoHo sushi spot (231 Sullivan Street); confirmed single location.
    # Avocado roll, the cheapest confirmed menu item.
    "SOHO SUSHI": 750,
    # SoHo Thai spot (141 Grand Street); confirmed single location. Pad
    # Thai, the cheapest confirmed menu item.
    "SOHO THAI": 1900,
    # Yorkville/UES restaurant (1708 2nd Avenue); confirmed single
    # location -- an unrelated, separately-run restaurant nearby happens
    # to share the plain "Sojourn" name, not the same business. Roasted
    # beet salad, the cheapest confirmed food item.
    "SOJOURN SOCIAL": 1700,
    # Korean spot (315 5th Avenue); confirmed single location. Spicy
    # rice cake with fried squid, the cheapest confirmed dish.
    "SOJU HAUS": 1095,
    # East Harlem Mexican diner (2061 2nd Avenue); confirmed single
    # location -- a same-named "Sol Maya" in Whittier, CA is a
    # Salvadoran pupuseria, a different cuisine/concept, judged an
    # unrelated coincidence rather than a real chain. 2 eggs any style
    # with meat, the cheapest confirmed typical-meal item.
    "SOL MAYA RESTAURANT": 1199,
    # Upper East Side Mexican spot (1825 2nd Avenue); confirmed single
    # location -- the chef's other restaurants (El Fish, Toloache,
    # Tacuba, La Chula) are separate, unrelated concepts, not Soledad
    # locations. Albondigas, the cheapest confirmed menu item.
    "SOLEDAD": 2200,
    # Upper West Side cafe (104 West 71st Street); confirmed single
    # location -- a cross-listed Jersey City "Solid State Coffee" in
    # some directories is judged a listing error, not a real second
    # site. Scrambled State sando, the cheapest confirmed menu item.
    "SOLID STATE COFFEE": 1300,
    # Chelsea salad counter (520 8th Avenue); confirmed single location.
    # Create-your-own salad (base price), the cheapest confirmed menu
    # item.
    "SOMA SALADS": 1200,
    # Hell's Kitchen Mexican spot since 1983 (303 West 48th Street);
    # confirmed single location -- other same-named "Sombrero" spots
    # found elsewhere (Nanuet, LES, Hasbrouck Heights) are confirmed
    # separate, unrelated businesses. Elote de feria, the cheapest
    # confirmed item.
    "SOMBRERO": 1000,
    # Lower East Side spot (65 Rivington Street); confirmed single
    # location. "A Proper Aussie Pie," the cheapest confirmed menu item.
    "SONNYBOY": 2500,
    # East Village Thai spot (204 East 13th Street); confirmed single
    # location. Had Yai chicken, the cheapest confirmed small-bite item.
    "SOOTHR": 1400,
    # Murray Hill Turkish spot (535 3rd Avenue); confirmed single
    # location. Adana kebab (wrap or with home bread), the cheapest
    # confirmed menu item.
    "SOPHRA GRILL": 1350,
    # Batch 115 (2026-11-12): carryovers from batch 114 plus the DB slice
    # "Sopo" through "Stage Star Deli."
    # Chinatown spot (36 Eldridge Street); confirmed single location.
    # Stir-fried rice vermicelli, the cheapest confirmed menu item.
    "SONG BO YUAN": 795,
    # Bryant Park-area pub (16 East 41st Street); confirmed single
    # location. Scotch egg, the cheapest confirmed menu item.
    "SONNY'S PUB": 1500,
    # East Village Korean spot (108 East 4th Street); confirmed single
    # location. Mung-bean Korean pancake, the cheapest confirmed savory
    # item (tasting menus run $75-$90, not the "typical meal" here).
    "SOOGIL": 1000,
    # Midtown East falafel counter (1108 Lexington Avenue); a second
    # location once existed nearby but is now closed, confirmed single
    # active location. Side of falafel, the cheapest confirmed item.
    "SOOM SOOM": 625,
    # Chelsea Korean spot (463 7th Avenue); confirmed single location.
    # Baked tofu plate, the cheapest confirmed menu item.
    "SOPO": 1249,
    # Koreatown spot (2 West 32nd Street); confirmed single location.
    # Tteokbokki, the cheapest confirmed menu item.
    "Sorimmara": 1499,
    # Greenwich Village Italian spot (56 University Place); confirmed
    # single location. Bruschetta la classica, the cheapest confirmed
    # menu item.
    "SORSO": 1600,
    # West Village Italian spot (140 West 13th Street); confirmed single
    # location. Caesar/arugula salad, the cheapest confirmed menu item.
    "SOTTO 13": 1600,
    # Harlem pizzeria (227 Lenox Avenue); this is the only Manhattan
    # Sottocasa -- the brand's other location is in Boerum Hill,
    # Brooklyn, outside this project's Manhattan-only scope. Marinara
    # pizza, the cheapest confirmed menu item.
    "SOTTOCASA PIZZERIA": 1690,
    # East Village macrobiotic spot (326 East 6th Street); prior UWS and
    # Park Slope locations have closed, confirmed single active
    # location. Macro plate, the cheapest confirmed menu item.
    "SOUEN": 1500,
    # SoHo music venue (200 Varick Street); confirmed single location.
    # Calamari frite or trio of beef sliders, the cheapest confirmed
    # food item.
    "SOUNDS OF BRAZIL (SOB'S)": 1500,
    # "The Original Soup Kitchen," Midtown spot (259 West 55th Street);
    # a 2006 expansion plan didn't result in lasting additional
    # locations, confirmed single active location. Minestrone/lentil/
    # tomato basil soup, the cheapest confirmed menu item.
    "SOUP KITCHEN": 700,
    # Lower East Side billiards/ping-pong lounge with a real small food
    # menu (110 Delancey Street); confirmed single location. Gourmet
    # cheese panini or sandwich of the day, the cheapest confirmed item.
    "SOUR MOUSE": 800,
    # West Village Yunnan spot (16 West 8th Street); confirmed single
    # location. Stir-fried rice noodle, the cheapest confirmed menu
    # item.
    "SOUTH OF THE CLOUDS": 1399,
    # Midtown West Japanese spot (19 West 45th Street); confirmed single
    # location. Mentaiko pasta, the cheapest confirmed menu item.
    "SOZAI": 1700,
    # Lower East Side Italian spot (231 Eldridge Street); confirmed
    # single location. Caprese salad, the cheapest confirmed standalone
    # item (pastas start at $24).
    "SPAGHETTI INCIDENT": 1400,
    # East Village wine bar with a real food menu (413 East 12th
    # Street); confirmed single location. One-selection cheese/salumi
    # board, the cheapest confirmed item (pastas start at $29).
    "SPES": 1300,
    # Upper West Side Chinese hot pot spot (928 Amsterdam Avenue);
    # confirmed single location. Shrimp summer rolls, the cheapest
    # confirmed app (AYCE hot pot is $34, not the "typical meal" here).
    "SPICE LAMB": 1095,
    # Midtown East Indian spot (1047 2nd Avenue); confirmed single
    # location despite nearby-neighborhood name collisions elsewhere in
    # the city. Samosa, the cheapest confirmed menu item.
    "SPICE MANTRA": 750,
    # Upper West Side Italian spot, "Spiga Trattoria" (57 West 84th
    # Street); a separate, unrelated business from "Spiga Restaurant"
    # below despite the shared short name -- no shared-ownership
    # evidence found. Soup of the day, the cheapest confirmed menu
    # item.
    "SPIGA": 1495,
    # Upper East Side Italian spot, "Spiga Ristorante & Cocktail Bar"
    # (808 Lexington Avenue); a separate, unrelated business from
    # "Spiga" above. Shrimp cocktail, the cheapest confirmed antipasto
    # item.
    "SPIGA RESTAURANT": 2100,
    # East Village bakery (137 1st Avenue); confirmed single location.
    # Original cinnamon roll, the cheapest confirmed menu item.
    "SPIRALS": 1100,
    # Washington Heights Chinese spot (2038 Amsterdam Avenue); confirmed
    # single location, unrelated to the defunct Florida theme park of
    # the same name. Roast pork egg roll (1 pc), the cheapest confirmed
    # menu item.
    "SPLENDID CHINA": 200,
    # Financial District wine bar with a real food menu (40 Exchange
    # Place); confirmed single location. Marinated olives or smashed
    # cucumber salad, the cheapest confirmed menu item.
    "SPLIT EIGHTS": 900,
    # Chinatown bakery (121 Baxter Street); confirmed single location.
    # Original sponge cake, the cheapest confirmed menu item.
    "SPONGIES CAFE": 100,
    # Murray Hill pizzeria (587 3rd Avenue); confirmed single location.
    # Cheese pizza slice, the cheapest confirmed menu item.
    "SPOTO PIZZA": 472,
    # Chinatown spot (153 Centre Street); confirmed single location,
    # distinct from "Spring Cafe Aspen" below despite the similar name
    # (different menu/branding, no shared-ownership evidence). Braised
    # tofu skin bao bun, the cheapest confirmed menu item.
    "SPRING CAFE": 750,
    # West Village spot (14 West 4th Street); confirmed single location,
    # distinct from "Spring Cafe" above. Coconut macaroon, the cheapest
    # confirmed item (mains start at $12+).
    "SPRING CAFE ASPEN": 450,
    # West Village pizzeria (65 Carmine Street); confirmed single
    # location. 9" plain pizza, the cheapest confirmed menu item.
    "SPUNTO": 1500,
    # Midtown rooftop bar inside the Archer Hotel (45 West 38th Street);
    # confirmed single location. Bacon-wrapped jalapenos, the cheapest
    # confirmed food item (most apps run $21-22, burger $26).
    "SPYGLASS ROOFTOP": 1500,
    # Tribeca diner (33 Leonard Street); confirmed single location.
    # Pizza burger, the cheapest confirmed menu item.
    "SQUARE DINER": 975,
    # Financial District diner (80 Beekman Street); confirmed single
    # location. Pancakes or French toast, the cheapest confirmed menu
    # item.
    "SQUIRE'S DINER": 850,
    # Times Square hotel dining operation inside the Knickerbocker
    # Hotel (1466 Broadway); confirmed single location for this combined
    # St. Cloud Rooftop / Charlie Palmer operation. Chips & dip, the
    # cheapest confirmed item (Charlie Palmer breakfast items start at
    # $22).
    "ST. CLOUD, CHARLIE PALMER AT THE KNICK": 1800,
    # East Village pub (117 Avenue A); confirmed single location.
    # French onion soup, the cheapest confirmed item (burgers/mains
    # $10+).
    "ST. DYMPHNA'S": 400,
    # West Village coffee shop (74 7th Avenue South); confirmed single
    # location. Mini baguette or focaccia sandwich, the cheapest
    # confirmed menu item.
    "ST. GEORGE COFFEE": 600,
    # West Village wine bar with a real food menu (183 West 10th
    # Street); confirmed single location. Marinated olives, the
    # cheapest confirmed savory item.
    "ST. JARDIM": 600,
    # Midtown West pub, "St. Pat's Bar & Grill" (22 West 46th Street);
    # confirmed single location. French onion soup, the cheapest
    # confirmed menu item.
    "ST. PATRICK'S BAR AND GRILL": 700,
    # West Village spot (302 West 4th Street); confirmed single
    # location, no other "St. Tropez" NYC restaurant identified. PEI
    # oyster (each), the cheapest confirmed standalone item (burger is
    # $24).
    "ST. TROPEZ": 250,
    # Financial District deli (26 Vesey Street); confirmed single
    # location. French toast or three-pancake breakfast, the cheapest
    # confirmed menu item.
    "STAGE DOOR DELI": 625,
    # Midtown deli (105 West 55th Street); confirmed single location.
    # Grilled cheese, the cheapest confirmed menu item.
    "STAGE STAR DELI": 675,
    # Batch 116 (2026-11-12): the DB slice "Star on 18th Diner Cafe"
    # through "Supreme Eats Pizza & Pasta."
    # Hudson Yards/Hell's Kitchen coffee shop (454 9th Avenue);
    # confirmed single location. Egg and cheese sandwich, the cheapest
    # confirmed menu item.
    "STARSTRUCK COFFEE": 1088,
    # Empire State Building restaurant (350 5th Avenue); confirmed
    # single location. State Beef Burger, the cheapest confirmed menu
    # item.
    "STATE GRILL AND BAR": 2800,
    # Hell's Kitchen/Garment District French bistro (496 9th Avenue);
    # confirmed single location. Prix fixe lunch (starter + entree +
    # dessert), the cheapest confirmed representative order.
    "STEAK FRITES BISTRO": 4000,
    # Midtown East steakhouse-to-go (642 Lexington Avenue); confirmed
    # single location. 6oz USDA Prime Ranch Steak, the cheapest
    # confirmed menu item.
    "STEAK STREET": 1849,
    # Upper East Side cafe/wine bar (1705 1st Avenue); confirmed single
    # location. Mesquite Turkey sandwich, the cheapest confirmed
    # substantial item.
    "STELLA & FLY": 700,
    # Public food hall inside Macy's Herald Square (151 West 34th
    # Street), "Stella 34 Trattoria" -- genuinely open to all shoppers,
    # not a private/ticketed venue; confirmed single location. Garlic
    # piadine, the cheapest confirmed menu item.
    "STELLA 34": 800,
    # Chelsea pizzeria (110 9th Avenue); confirmed single location.
    # Regular slice, the cheapest confirmed menu item.
    "STELLA'S PIZZA": 200,
    # Garment District dumpling/potsticker shop (224 West 35th Street);
    # confirmed single location. Classic flavor dumpling, the cheapest
    # confirmed menu item.
    "STICK TO MY POT": 599,
    # Lower East Side Thai restaurant (85 Orchard Street); confirmed
    # single location. Pad Thai, the cheapest confirmed full entree.
    "STICKY RICE": 1400,
    # SoHo cafe (379 Broome Street); independently branded from the
    # separate "Stone Street Coffee Roasters" retail/roasting brand --
    # confirmed single location of this specific cafe concept. Breakfast
    # burrito, the cheapest confirmed menu item.
    "STONE STREET COFFEE SOHO": 1300,
    # Financial District tavern (85 Pearl Street / 52 Stone Street);
    # confirmed single location. Classic burger, the cheapest confirmed
    # menu item.
    "STONE STREET TAVERN (@ 52 STONE ST)": 1600,
    # Hell's Kitchen Brazilian cafe (342 West 57th Street); confirmed
    # single location. Chicken croquette, the cheapest confirmed savory
    # item.
    "STOP BY CAFE": 540,
    # Inwood Dominican restaurant (537 West 207th Street); confirmed
    # single location. Ham and cheese sandwich (jamon y queso), the
    # cheapest confirmed menu item.
    "STOP809": 400,
    # "The Storehouse NYC," a Flatiron/Chelsea Irish pub (757 6th
    # Avenue); confirmed single location. Chicken fingers, the cheapest
    # confirmed menu item.
    "STORE HOUSE": 1400,
    # Chinatown dessert shop (34A Mott Street); confirmed single
    # location. Ice cream cone, the cheapest confirmed menu item.
    "STRAWBERRY HOME": 400,
    # East Village omakase/vinyl bar above the Nublu music venue (151
    # Avenue C); confirmed single location. 12-piece omakase, the
    # cheapest confirmed menu item (flat-priced tasting format, same
    # convention already used for Mori's $125 omakase in batch 81).
    "STUDIO 151 / NUBLU": 8000,
    # In-store cafe at the flagship Bloomingdale's (1000 3rd Avenue);
    # genuinely open to all shoppers, same public-access judgment call
    # already used for Stella 34 above; confirmed single location under
    # this name (distinct from the similarly-named but different "59th
    # & Lex Cafe" brand at other Bloomingdale's stores). Egg sandwich,
    # the cheapest confirmed menu item.
    "STUDIO 59": 1100,
    # Cafe inside the Studio Museum in Harlem (144 West 125th Street),
    # run by Settepani (a separate Harlem bakery with its own
    # standalone location, not disqualifying this museum cafe);
    # confirmed single location under this name. Breakfast pastry, the
    # cheapest confirmed menu item.
    "STUDIO CAFE": 500,
    # Midtown East Thai restaurant, "Sukhumvit 51" (224 East 51st
    # Street); confirmed single location. Spring roll, the cheapest
    # confirmed menu item.
    "SU KHUM VIT 51": 700,
    # Morningside Heights/Columbia-adjacent sandwich shop (1213
    # Amsterdam Avenue); confirmed single location. Chicken cutlet
    # sandwich, the cheapest confirmed named sandwich.
    "SUBCONSCIOUS": 1099,
    # Upper West Side restaurant, "Ashford & Simpson's Sugar Bar" (254
    # West 72nd Street); confirmed single location. Salmon and spinach
    # dumplings, the cheapest confirmed item.
    "SUGAR BAR": 1300,
    # Harlem cafe (410 West 145th Street); confirmed single location.
    # "C-Train" egg and cheddar sandwich, the cheapest confirmed menu
    # item.
    "SUGAR HILL CAFE": 500,
    # Financial District breakfast/brunch cafe (45 John Street);
    # confirmed single location. Scrambled eggs and toast, the cheapest
    # confirmed menu item.
    "SUITED": 1350,
    # West Village Italian bookstore-bistro (41 Carmine Street);
    # confirmed single location. Cavolo nero salad, the cheapest
    # confirmed full dish (a dessert runs slightly cheaper but a salad
    # is the more representative "meal" item).
    "SULLALUNA": 1700,
    # SoHo taqueria (71 Sullivan Street); confirmed single location --
    # unrelated to the law firm Sullivan & Cromwell or Sullivan Street
    # Bakery despite the shared street name. Taco (barbacoa de res or
    # carne asada), the cheapest confirmed menu item.
    "SULLIVAN TAQUERIA": 550,
    # Upper East Side Mediterranean/Turkish spot, "Sultan Mediterranean
    # Cuisine" (791 Lexington Avenue); confirmed single location.
    # Shepherd salad, the cheapest confirmed menu item.
    "SULTAN": 1695,
    # Upper West Side sushi restaurant (964 Amsterdam Avenue); confirmed
    # single location. Sushi lunch special, the cheapest confirmed
    # representative order.
    "SUMA SUSHI": 1250,
    # Chinatown Cantonese/seafood restaurant (100 Bowery); confirmed
    # single location. Roast duck over rice, the cheapest confirmed
    # menu item.
    "SUN HONG WONG SEAFOOD RESTAURANT": 800,
    # Chinatown Cantonese restaurant (220 Canal Street); confirmed
    # single location. BBQ pork with rice, the cheapest confirmed
    # representative meal item.
    "SUN SAI GAI RESTAURANT": 1000,
    # East Village ice cream shop (95 East 10th Street); confirmed
    # single location. Sundae (2 scoops, 2 toppings), the cheapest
    # confirmed menu item.
    "SUNDAES AND CONES": 550,
    # Koreatown Korean-gelato shop (315 5th Avenue); confirmed single
    # location. Small (2 scoops), the cheapest confirmed menu item.
    "SUNDAES BEST": 650,
    # Lower East Side breakfast/brunch restaurant (88 Orchard Street);
    # confirmed single location. Avocado toast, the cheapest confirmed
    # full food item.
    "SUNDAY TO SUNDAY": 1500,
    # Kips Bay gastropub, "Sunday's Well" (360 3rd Avenue); confirmed
    # single location. Sunday Burger, the cheapest confirmed main item.
    "SUNDAYS WELL": 1500,
    # Midtown espresso bar (1196 6th Avenue); confirmed single location
    # -- unrelated to "Sunflower Gramercy" below despite the shared
    # "Sunflower" name (different concept, different neighborhood, no
    # shared-ownership evidence). Cheese empanada, the cheapest
    # confirmed menu item.
    "SUNFLOWER ESPRESSO BAR": 377,
    # Gramercy breakfast/brunch restaurant, "Sunflower - Gramercy" (335
    # 3rd Avenue); confirmed single location, unrelated to "Sunflower
    # Espresso Bar" above (see note there). Granola bowl or overnight
    # oats, the cheapest confirmed breakfast item.
    "SUNFLOWER GRAMERCY": 1400,
    # Lower East Side Korean restaurant (139 Division Street); confirmed
    # single location. Banchan rice bowl, the cheapest confirmed
    # representative meal item.
    "SUNN'S": 2000,
    # East Harlem Dominican/Latin restaurant, "Sunset Restaurant Grill"
    # (29 East 104th Street); confirmed single location. Mini desayuno
    # (breakfast item), the cheapest confirmed menu item.
    "SUNSET RESTAURANT": 521,
    # West/Greenwich Village taqueria (169 Bleecker Street); confirmed
    # single location. Pollo verde burrito, the cheapest confirmed
    # burrito.
    "SUPER BURRITO": 1295,
    # Financial District Chinese restaurant (77 Pearl Street); confirmed
    # single location. Chicken fried rice, the cheapest confirmed menu
    # item.
    "SUPER GOLDEN CHOPSTICKS": 850,
    # Upper West Side/Morningside coffee and bakery counter (196 West
    # 108th Street); confirmed single location under this name. Donut,
    # the cheapest confirmed menu item. (A separate DOHMH registration,
    # "Super Nice Pizza," shares this exact address but could not be
    # confirmed as the same current operation -- outside sources place
    # a pizza counter under a near-identical name at a different
    # address, 975 Amsterdam Avenue -- so that one was left unpriced
    # rather than guessed; see next-step notes.)
    "SUPER NICE COFFEE AND BAKERY": 450,
    # Upper East Side Chinese restaurant (1502 1st Avenue); confirmed
    # single location. Steamed pork and chive dumplings, the cheapest
    # confirmed menu item.
    "SUPER TASTE": 995,
    # East Village vegetarian burger restaurant (119 Avenue A); the
    # original smaller counter at 430 East 9th Street has closed, this
    # is now the sole active location. Sloppy Dave or spicy lentils &
    # cornbread, the cheapest confirmed menu item.
    "SUPERIORITY BURGER": 1700,
    # Lower East Side bakery (120 Rivington Street); confirmed single
    # location. Traditional croissant, the cheapest confirmed menu
    # item.
    "SUPERMOON BAKEHOUSE": 600,
    # East Village Italian restaurant (156 East 2nd Street); confirmed
    # single location. Spaghetti al limone, the cheapest confirmed
    # pasta/main item.
    "SUPPER": 2395,
    # Chinatown dim sum/cafeteria-style spot (250 Grand Street);
    # confirmed single location -- unrelated to "Supper" above despite
    # the shared root word. Steamed traditional pork bun, the cheapest
    # confirmed menu item.
    "SUPPERBOWL X DIM SUM BLOOM": 199,
    # West/Greenwich Village Italian restaurant, "Suprema Provisions"
    # (305 Bleecker Street); confirmed single location. Truffle deviled
    # eggs, the cheapest confirmed item.
    "SUPREMA": 900,
    # East Harlem pizzeria (1590 Lexington Avenue); confirmed single
    # location. Two-slices-and-a-drink special, the cheapest confirmed
    # menu item.
    "SUPREME EATS PIZZA & PASTA": 699,
    # Batch 117 (2026-11-12, partial -- session WebSearch budget ran
    # out after 7 of ~95 candidates; most of the "SUSHI *" cluster plus
    # "Surf City Pizzeria III" through "Szechuan Gourmet" carried over
    # to a future batch, see AI_LOG.md/HANDOFF.md for the full list).
    # East Harlem pizzeria, "Supreme Pizza NY" (200 East 116th Street);
    # confirmed single location. Cheese pizza slice, the cheapest
    # confirmed menu item.
    "SUPREME PIZZA": 225,
    # Chinatown Shanghainese restaurant (100 Mott Street); confirmed
    # single location. Scallion pancake, the cheapest confirmed menu
    # item.
    "SUPREME RESTAURANT": 595,
    # Chelsea sushi spot (174 7th Avenue); confirmed single location.
    # Chicken teriyaki roll, the cheapest confirmed real food item
    # (miso soup is a side, not used as the "typical meal" here).
    "SUSHI 21": 795,
    # SoHo sushi spot (295 Mercer Street); confirmed single location.
    # California roll, the cheapest confirmed menu item.
    "SUSHI 295 MERCER": 995,
    # Garment District sushi spot (224 West 35th Street); confirmed
    # single location. Yellowtail scallion roll, the cheapest confirmed
    # menu item.
    "SUSHI 35 WEST": 900,
    # West Village omakase-only BYOB sushi counter (456 Hudson Street,
    # no a la carte roll menu); confirmed single location. Spicy tuna
    # (single piece), the cheapest confirmed item.
    "SUSHI 456": 1200,
    # Upper East Side sushi spot, "Sushi 88 of NYC" (1680 1st Avenue);
    # confirmed single location. Salmon avocado roll, the cheapest
    # confirmed menu item.
    "SUSHI 88": 900,
    # Batch 118 (2026-11-12): the remainder of batch 117's DB slice,
    # "Surf City Pizzeria III" through "Szechuan Gourmet," carried over
    # after the prior batch's WebSearch budget ran out on "Sushi 88."
    # Dense cluster of individually-named sushi restaurants; two
    # candidates ("Sushi Tokyo NYC" sourced to 121 W 19th St vs our DB
    # row's 660 Amsterdam Avenue -- a different neighborhood entirely;
    # "Sushi Makoto" sourced to 208 W 14th St vs our DB row's 204 West
    # 14th Street) were excluded on address mismatches too large to
    # trust, same caution as Mira (batch 77) and Morgan Cafe (batch 80).
    # Upper East Side pizzeria (1140 1st Avenue), the first Manhattan
    # outpost of a Brooklyn-based mini-chain -- only one Manhattan
    # location, eligible per the Manhattan-only-scope convention.
    # Regular cheese slice, the cheapest confirmed menu item.
    "SURF CITY PIZZERIA III": 416,
    # Washington Heights Thai spot (4131 Broadway); confirmed single
    # location. Curry puff empanada (4pc), the cheapest confirmed menu
    # item.
    "SUROSS THAI BISTRO": 695,
    # Upper East Side omakase counter (317 East 75th Street); confirmed
    # single location. 19-course omakase, the cheapest confirmed format
    # (flat-priced, same convention as Mori/Studio 151).
    "SUSHI AKIRA": 22000,
    # Midtown East sushi spot (38 East 51st Street); confirmed single
    # location. Cooked squid legs nigiri (1pc), the cheapest confirmed
    # menu item.
    "SUSHI ANN": 250,
    # Union Square-area omakase counter (15 East 15th Street); confirmed
    # single location. 16-course omakase, the cheapest confirmed format.
    "SUSHI AOZORA": 16500,
    # Midtown sushi counter inside the Empire State Building (15 West
    # 33rd Street); confirmed single location. Classic omakase, the
    # cheapest confirmed format.
    "SUSHI BEAUU": 10000,
    # Chelsea sushi spot (334 8th Avenue); confirmed single location.
    # Chef's Selection tasting, the cheapest confirmed format.
    "SUSHI BLOSSOMS": 8500,
    # Flatiron-area omakase counter (922 Broadway); part of the
    # national "Scratch Restaurants" group (other outposts in LA/Vegas/
    # etc.) but confirmed only one NYC/Manhattan location. Tasting menu,
    # the cheapest confirmed format.
    "SUSHI BY SCRATCH": 24500,
    # Midtown sushi counter; DOHMH still lists it at a pre-move address
    # (167 Madison Avenue) though the business relocated to 28 East
    # 33rd Street in Feb 2025, confirmed the same single-location
    # business. Cucumber roll, the cheapest confirmed menu item.
    "SUSHI BY WOO": 600,
    # Gramercy-area omakase counter (208 3rd Avenue); confirmed single
    # location. Lunch omakase, the cheapest confirmed format.
    "SUSHI DAIRO": 9500,
    # Midtown West sushi/ramen combo spot (330 West 58th Street);
    # confirmed single location -- "Damo Ramen" is a sub-menu of the
    # same business, not a separate location. Gyoza, the cheapest
    # confirmed menu item.
    "SUSHI DAMO/ DAMO RAMEN": 980,
    # Midtown (Diamond District) sushi spot (26 West 47th Street);
    # confirmed single active location -- a second address under this
    # name (224 West 35th Street) is confirmed closed per Yelp.
    # Cucumber roll, the cheapest confirmed menu item.
    "SUSHI FUSSION": 475,
    # Upper East Side sushi spot (1403 2nd Avenue); confirmed single
    # location. A.C. roll, the cheapest confirmed menu item.
    "SUSHI GAMA": 650,
    # Upper East Side sushi spot (1065 1st Avenue); confirmed single
    # location, distinct from the unrelated "Sushi Ginza Onodera" and a
    # same-named Brooklyn spot (outside Manhattan). California roll, the
    # cheapest confirmed menu item.
    "SUSHI GINZA": 1000,
    # Upper East Side sushi spot (1576 3rd Avenue); confirmed single
    # location. California roll, the cheapest confirmed menu item.
    "SUSHI GODA": 1100,
    # Lower East Side sushi spot (50 Eldridge Street); confirmed single
    # location. Salmon roll, the cheapest confirmed menu item.
    "SUSHI HATSUNE": 1300,
    # Midtown East sushi spot (355 East 50th Street); confirmed single
    # location. 14-course AYCE-style omakase, the cheapest confirmed
    # format.
    "SUSHI HAYASHI": 9800,
    # SoHo omakase counter (135 Sullivan Street); confirmed single
    # location. Lunch omakase, the cheapest confirmed format.
    "SUSHI IKUMI": 15000,
    # Upper East Side omakase counter (316 East 84th Street); confirmed
    # single location. Tasting menu, the cheapest confirmed format.
    "SUSHI JIN": 12000,
    # Upper West Side omakase counter (244 West 72nd Street); confirmed
    # single location. 15-course omakase, the cheapest confirmed
    # format.
    "SUSHI KAITO": 11500,
    # West Village omakase counter (357 6th Avenue); most outside
    # sources spell the business "Sushi Katsuei," but DOHMH's "Sushi
    # Katsui" registration shares this exact address, confirming the
    # same business. A separate Brooklyn location (210 7th Avenue)
    # doesn't disqualify it under the Manhattan-only-scope convention.
    # Signature omakase, the cheapest confirmed format.
    "SUSHI KATSUI": 13000,
    # Upper West Side sushi spot (163 West 71st Street); confirmed
    # single location. Bluefin tuna don, the cheapest confirmed menu
    # item.
    "SUSHI KOYA": 5500,
    # Inwood sushi spot (431 West 202nd Street); confirmed single
    # location. "Mambo #5" roll, the cheapest confirmed menu item.
    "SUSHI MAMBO": 1200,
    # Upper West Side omakase counter (286 Columbus Avenue); confirmed
    # single location. 12-course omakase, the cheapest confirmed
    # format.
    "SUSHI MASU": 5800,
    # East Village omakase counter (130 Saint Marks Place); confirmed
    # single location. 18-course omakase, the cheapest confirmed format
    # (flat-priced, the only format offered).
    "SUSHI MUMI": 25000,
    # West Village dinner omakase counter (23 Commerce Street);
    # confirmed single location. Dinner omakase, the cheapest confirmed
    # format.
    "SUSHI NAKAZAWA": 18000,
    # Upper East Side sushi spot (304 East 62nd Street); confirmed
    # single location. Salmon nigiri, the cheapest confirmed menu item.
    "SUSHI NIKKEI": 450,
    # Upper East Side omakase counter (181 East 78th Street); confirmed
    # single location. "Ash Room" omakase, the cheapest confirmed
    # format.
    "SUSHI NOZ": 25000,
    # Lower East Side omakase counter (22 Orchard Street); confirmed
    # single location. "Dining Table" omakase, the cheapest confirmed
    # format.
    "SUSHI OKU": 8500,
    # SoHo omakase counter (196 Prince Street); confirmed single
    # location. 14-course omakase, the cheapest confirmed format.
    "SUSHI OUJI": 14900,
    # Upper East Side sushi spot spanning two adjacent addresses (1584-
    # 1586 2nd Avenue); confirmed single combined operation, not two
    # locations. Salmon nigiri, the cheapest confirmed menu item.
    "SUSHI REN / OMAKASE SHIHOU": 900,
    # Murray Hill sushi spot (216 East 39th Street); confirmed single
    # location. Edamame, the cheapest confirmed menu item.
    "SUSHI RYUSEI": 600,
    # NoLIta omakase counter (301 Elizabeth Street); confirmed single
    # location. 17-course omakase, the cheapest confirmed format.
    "SUSHI SAIKOU": 12000,
    # Upper East Side omakase counter (401 East 73rd Street); confirmed
    # single location. Starting-tier omakase, the cheapest confirmed
    # format.
    "SUSHI SASABUNE NEW YORK": 7000,
    # Midtown/Murray Hill sushi spot (30 East 33rd Street); confirmed
    # single location. "Mango/Asparagus/Avocado" special roll, the
    # cheapest confirmed menu item.
    "SUSHI SEN-NIN": 500,
    # Midtown omakase counter (3 East 41st Street); confirmed single
    # location. Omakase, the cheapest confirmed format.
    "SUSHI SHO": 45000,
    # Upper East Side sushi spot, "Sushi Spot -- 78 Street" (226 East
    # 78th Street); confirmed single location -- distinct from an
    # unrelated same-named Brooklyn business. Shrimp avocado roll, the
    # cheapest confirmed menu item.
    "SUSHI SPOT": 695,
    # Hell's Kitchen sushi spot (462 9th Avenue); confirmed single
    # location. Spicy salmon roll, the cheapest confirmed menu item.
    "SUSHI STAR": 900,
    # Upper East Side sushi spot (1577 York Avenue); confirmed single
    # location. Philadelphia roll, the cheapest confirmed menu item.
    "SUSHI SUKI": 650,
    # Midtown/Garment District sushi counter branded "Watami Japanese"
    # (40 West 37th Street); confirmed single Manhattan location,
    # unrelated to a same-named chain in Indianapolis/elsewhere. Omakase
    # (10pc nigiri + roll), the cheapest confirmed format.
    "SUSHI WATAMI": 4800,
    # Upper West Side sushi spot (251 West 72nd Street); confirmed
    # single location. Spicy tuna roll, the cheapest confirmed menu
    # item.
    "SUSHI YASAKA": 650,
    # Midtown East sushi spot (204 East 43rd Street); confirmed single
    # location. Miso soup, the cheapest confirmed standalone item
    # (nigiri/sushi runs considerably higher).
    "SUSHI YASUDA": 550,
    # Midtown West omakase counter (348 West 57th Street); confirmed
    # single location. 16-course omakase, the cheapest confirmed
    # format.
    "SUSHI YOLO": 10900,
    # Midtown East omakase counter (246 East 51st Street); confirmed
    # single location, distinct from an unrelated Queens "Sushi You"
    # and Brooklyn "Sushi Yu." Omakase, the cheapest confirmed format.
    "SUSHI YOU": 6000,
    # Hell's Kitchen omakase counter (640 10th Avenue); confirmed single
    # location. 12-course omakase, the cheapest confirmed format.
    "SUSHIICHI": 9000,
    # Times Square kaiten-sushi spot (667 8th Avenue); a massive
    # international chain (hundreds of locations in Japan/Asia) but
    # explicitly reported as its first and only US location, eligible
    # per the Manhattan-only-scope convention. Bigeye tuna/shrimp 2pc
    # plate, the cheapest confirmed menu item.
    "SUSHIRO TIMES SQUARE": 500,
    # Financial District ramen/sushi spot (34 Water Street); confirmed
    # single location. Edamame or harumaki, the cheapest confirmed menu
    # item.
    "SUSUKINO RAMEN & SAKE": 500,
    # Sutton Place-area bar with a real food menu (1074 1st Avenue);
    # confirmed single location. Bar room fries, the cheapest confirmed
    # menu item.
    "SUTTON BAR ROOM": 990,
    # Sutton Place-area cafe (1026 1st Avenue); confirmed single
    # location. Toast, the cheapest confirmed menu item.
    "SUTTON CAFE": 275,
    # West Village Ukrainian restaurant (64 Carmine Street); confirmed
    # single location. Borscht (lunch), the cheapest confirmed menu
    # item.
    "SVETA": 1000,
    # Union Square-area cat cafe (21 East 17th Street); confirmed
    # Queens locations (Flushing, Fresh Meadows) under the same brand,
    # but only one Manhattan location, eligible per the Manhattan-only-
    # scope convention. Plain-flavor ice cream, the cheapest confirmed
    # menu item.
    "SWEET CATS ARCADE": 600,
    # Koreatown churro counter (11 West 32nd Street); confirmed single
    # location. Regular churro, the cheapest confirmed menu item.
    "SWEET CHURROS": 350,
    # Lower East Side cafe (100 Orchard Street); confirmed single
    # location. Americano, the cheapest confirmed menu item.
    "SWEET DREAMS CAFE": 425,
    # East Village wine bar with a real food menu (29 2nd Avenue);
    # confirmed single location. Marinated olives, the cheapest
    # confirmed menu item.
    "SWEET LINDA": 800,
    # Chinatown dessert shop (106 Mott Street); confirmed single
    # location. Small bingsoo, the cheapest confirmed menu item.
    "SWEET MOMENT": 800,
    # Tribeca/Chinatown bakery (135 Walker Street); confirmed single
    # location -- a differently-named "Sweets Bakery Cafe" in Queens is
    # a different business, outside Manhattan. Cheese tart, the
    # cheapest confirmed menu item.
    "SWEETS BAKERY": 400,
    # Chelsea/Garment District croffle shop (143 West 29th Street);
    # confirmed single location. Single croffle, the cheapest confirmed
    # menu item.
    "SWEETS LABORATORY BY HANAMIZUKI": 950,
    # East Village pub (34 East 4th Street); confirmed single location.
    # Mac and cheese, the cheapest confirmed menu item.
    "SWIFT HIBERNIAN LOUNGE": 700,
    # Theater District jazz club (349 West 46th Street); confirmed
    # single location. Nachos platter, the cheapest confirmed menu
    # item.
    "SWING 46 JAZZ AND SUPPER CLUB": 1600,
    # NoMad mini-golf bar (35 West 29th Street); an international brand
    # ("Swingers Crazy Golf," UK + other US cities) but confirmed only
    # one Manhattan location. Waffle fries, the cheapest confirmed menu
    # item.
    "SWINGERS": 800,
    # East Harlem West African restaurant (1664 Park Avenue); confirmed
    # single location. Sweet plantain (alloco), the cheapest confirmed
    # menu item.
    "SYLLA": 850,
    # Harlem institution (328 Lenox Avenue, aka Malcolm X Boulevard);
    # confirmed single location, no branches. Side order, the cheapest
    # confirmed menu item.
    "SYLVIA'S": 450,
    # Morningside Heights/Columbia-area Greek restaurant (544 West
    # 113th Street); confirmed single location. Baklava, the cheapest
    # confirmed menu item.
    "SYMPOSIUM": 695,
    # Tribeca pub, "Smyth Tavern" (85 West Broadway); confirmed single
    # location. Warm baguette, the cheapest confirmed menu item.
    "SYMTH TAVERN": 500,
    # Batch 119 (2026-11-12): the DB slice "T & J Jamaican Flava"
    # through "TAQ," continuing past batch 118's "Szechuan Gourmet"
    # cutoff. Two candidates were excluded on address mismatches too
    # large to trust: "Tacos 1986 / Mixteca" (sourced to 1 Cornelia
    # St; our DB row is 162 West 4th Street -- a different address
    # entirely, likely a different "Tacos 1986" location or an
    # unrelated business) and "Tallow Steakhouse" (sourced to 436 5th
    # Avenue; our DB row is 424 5th Avenue -- a 12-number gap on the
    # same avenue, excluded out of caution per the Mira/Sushi Tokyo NYC
    # precedent rather than assumed close enough).
    # Upper East Side Jamaican restaurant (1257 Park Avenue); confirmed
    # single location. Cornmeal (breakfast item), the cheapest
    # confirmed menu item.
    "T & J JAMAICAN FLAVA": 550,
    # Midtown East Middle Eastern/kosher restaurant, "Tbites" (844 2nd
    # Avenue); confirmed single location. Falafel (hot appetizer), the
    # cheapest confirmed item (no cheaper standalone item found).
    "T BITES": 2150,
    # Midtown hotel restaurant inside the Hyatt Centric Times Square,
    # "T45 Market" (135 West 45th Street); genuinely public, not a
    # private/ticketed venue; confirmed single location. Small salad,
    # the cheapest confirmed menu item.
    "T- 45": 600,
    # Midtown entertainment venue with a public bar/food menu (7 East
    # 42nd Street); confirmed single location. Candied bacon and
    # popcorn, the cheapest confirmed food item.
    "T-SQUARED SOCIAL": 2200,
    # Midtown Uzbek/kosher restaurant (41 West 47th Street); confirmed
    # single location. Samsa (meat), the cheapest confirmed menu item.
    "TAAM TOV RESTAURANT": 850,
    # Upper East Side Japanese restaurant/yakitori bar (1435 2nd
    # Avenue); confirmed single location -- a same-named ramen business
    # once at a different address (540 9th Avenue) is confirmed closed,
    # not the same operation. Homemade gyoza, the cheapest confirmed
    # menu item.
    "TABATA": 1200,
    # Garment District steakhouse-sushi spot (315 West 36th Street);
    # confirmed single location. Classic maki roll, the cheapest
    # confirmed menu item.
    "TABERNACLE STEAKHOUSE": 2100,
    # East Village Japanese restaurant (131 Avenue A); confirmed single
    # location. Gyoza, the cheapest confirmed menu item.
    "TABETOMO": 1000,
    # Upper East Side French bistro, "Table d'Hote" (44 East 92nd
    # Street); confirmed single location. Bouchot mussels, the cheapest
    # confirmed menu item.
    "TABLE D'HOTE": 1600,
    # Midtown East deli/cafe (20 East 42nd Street); confirmed single
    # location. Plain bagel, the cheapest confirmed menu item.
    "TABLETIME": 100,
    # Chelsea bar with a real food menu (408 8th Avenue); confirmed
    # single location, distinct from an unrelated Queens "Taboo
    # Astoria." Mozzarella sticks, the cheapest confirmed food item.
    "TABOO LOUNGE": 800,
    # Union Square-area falafel/Middle Eastern spot (30 East 13th
    # Street); confirmed single location -- a planned 2021 franchise
    # expansion never materialized. Side falafel (3pcs), the cheapest
    # confirmed menu item.
    "TABOONETTE": 300,
    # Inwood restaurant/cafe/wine bar, "Tabu" (227 Dyckman Street);
    # confirmed single location, distinct from an unrelated Brooklyn
    # "Tabu Williamsburg" under a different concept. Empanada trio, the
    # cheapest confirmed menu item.
    "TABU": 800,
    # Theater District omakase counter (339 West 44th Street);
    # confirmed single location. 9-course omakase, the cheapest
    # confirmed format.
    "TACHI": 2800,
    # East Harlem taco spot (1884 Park Avenue); confirmed single active
    # location -- a second address (3210 Broadway) is confirmed closed.
    # Pinto bean tortilla, the cheapest confirmed menu item.
    "TACO HUT": 239,
    # Washington Heights taco spot (1495 Saint Nicholas Avenue);
    # confirmed single location. Regular taco, the cheapest confirmed
    # menu item.
    "TACO INN": 350,
    # Greenwich Village taco spot (15 East 13th Street); confirmed
    # single location. Taco, the cheapest confirmed menu item.
    "TACO LANE": 550,
    # Upper East Side taco spot (1742 2nd Avenue); confirmed single
    # location. Single taco, the cheapest confirmed menu item.
    "TACOS & TEQUILA": 425,
    # Upper West Side taco spot (968 Amsterdam Avenue); confirmed single
    # location. Taco, the cheapest confirmed menu item.
    "TACOS CANO": 500,
    # East Village taco spot (438 East 9th Street); confirmed single
    # location. Taco, the cheapest confirmed menu item.
    "TACOS CUAUTLA MORELOS": 600,
    # Midtown East taco spot (711 2nd Avenue); confirmed single
    # location, no common ownership with the similarly-named "Tacos
    # Times Square" confirmed. Tacos al pastor (3pcs), the cheapest
    # confirmed menu item.
    "TACOS GRAND CENTRAL": 1400,
    # Washington Heights taco spot (3887 Broadway); confirmed single
    # location. Tacos dorados (4pc), the cheapest confirmed menu item.
    "TACOS HEAVEN": 1500,
    # Chinatown spot (11 Pell Street); confirmed single location. Sweet
    # mung bean soup, the cheapest confirmed menu item.
    "TAIWAN BEAR HOUSE": 699,
    # Chinatown spot (3 Doyers Street); confirmed single location.
    # Marinated egg (1pc), the cheapest confirmed menu item.
    "TAIWAN PORK CHOP HOUSE": 150,
    # Chinatown taiyaki shop (119 Baxter Street); confirmed single
    # active location -- a Williamsburg (Brooklyn) location is
    # confirmed closed. Traditional taiyaki, the cheapest confirmed
    # menu item.
    "TAIYAKI NYC": 450,
    # Hell's Kitchen pizzeria (787 9th Avenue); confirmed single
    # location. Cheese slice, the cheapest confirmed menu item.
    "TAJ PIZZA": 399,
    # Financial District restaurant (85 Greenwich Street); confirmed
    # single location. One taco, the cheapest confirmed menu item.
    "TAJIN": 650,
    # Tribeca bakery (25 Murray Street); confirmed single Manhattan
    # location -- a Bushwick (Brooklyn) location doesn't disqualify
    # under the Manhattan-only-scope convention. Regular croissant, the
    # cheapest confirmed menu item.
    "TAKAHACHI BAKERY": 350,
    # Murray Hill spot, "Take31" (15 East 31st Street); confirmed
    # single location. Yuzu crab meat salad, the cheapest confirmed
    # menu item.
    "TAKE 31": 995,
    # Midtown East hotel restaurant inside the Shelburne Sonesta Hotel
    # (303 Lexington Avenue); genuinely public, not a private/ticketed
    # venue; confirmed single location. Toasted sourdough or bagel, the
    # cheapest confirmed menu item.
    "TAKE CARE": 600,
    # Upper East Side sushi spot (1143/1147 2nd Avenue); confirmed
    # single location. Edamame, the cheapest confirmed menu item.
    "TAKE SUSHI & BOWL": 500,
    # Lower East Side omakase counter (181 Essex Street); confirmed
    # single location. 15-course omakase, the cheapest confirmed
    # format.
    "TAKUMI OMAKASE": 8900,
    # Chelsea Market taco counter (75 9th Avenue); confirmed single
    # active location -- two other Manhattan addresses under this name
    # (230 Park Avenue/Urbanspace Vanderbilt, 570 Lexington Avenue) are
    # both confirmed closed. Taco, the cheapest confirmed menu item.
    "TAKUMI TACO": 600,
    # Upper West Side steakhouse, "Talia's Steakhouse & Grill" (668
    # Amsterdam Avenue); confirmed single location. Falafel (side), the
    # cheapest confirmed item.
    "TALIA'S STEAKHOUSE": 750,
    # Chelsea bakery/cafe (156 West 20th Street); confirmed single
    # location. Brown butter chocolate chunk cookie, the cheapest
    # confirmed menu item.
    "TALL POPPY": 400,
    # Midtown West Thai restaurant (58 West 56th Street); confirmed
    # single location. Spring roll (3pcs), the cheapest confirmed menu
    # item.
    "TAM MAI THAI": 1000,
    # Midtown East Thai restaurant (331 Lexington Avenue); confirmed
    # single active location -- a second address (230 7th Avenue) is
    # confirmed closed. Papaya salad, the cheapest confirmed menu item.
    "TAM SANG THAI KITCHEN": 1000,
    # East Harlem tamale spot (154B East 112th Street); confirmed
    # single location. Tamale, the cheapest confirmed menu item.
    "TAMALES LUPITA": 200,
    # Midtown East restaurant, "tan by Chef Richard Sandoval" (209 East
    # 49th Street); confirmed single location. Kale salad, the cheapest
    # confirmed menu item.
    "TAN": 1900,
    # Upper East Side Indian restaurant (175 East 83rd Street);
    # confirmed single location. Vegetable samosa, the cheapest
    # confirmed menu item.
    "TANDOOR OVEN": 695,
    # Upper East Side dumpling spot (1442 3rd Avenue); confirmed single
    # location. Five soup dumplings, the cheapest confirmed menu item.
    "TANG BY MR. SUN": 1300,
    # Midtown West Chinese restaurant (65 West 55th Street); confirmed
    # single location. Hot and sour soup, the cheapest confirmed menu
    # item.
    "TANG PAVILION": 395,
    # Midtown West restaurant/bar (204 West 55th Street); confirmed
    # single location. Warm banana bread, the cheapest confirmed menu
    # item.
    "TANNER SMITH'S": 900,
    # Lower East Side/Bowery bakery (79 Chrystie Street); confirmed
    # single Manhattan location -- a Jersey City location doesn't
    # disqualify under the Manhattan-only-scope convention. Hot dog
    # bun, the cheapest confirmed menu item.
    "TAO HONG BAKERY": 100,
    # Murray Hill bar, "Tap Haus 33" (14 East 33rd Street); confirmed
    # single location. Old fashioned fries, the cheapest confirmed menu
    # item.
    "TAP HAUS": 1300,
    # Midtown West wine room (401 West 54th Street); confirmed single
    # location. Cassava brava, the cheapest confirmed menu item.
    "TAPAS 54": 800,
    # Flatiron thin-crust pizzeria (32 East 21st Street); confirmed
    # single location. Plain slice, the cheapest confirmed menu item.
    "TAPPO": 300,
    # Tribeca taqueria/restaurant/bar (81 Warren Street); confirmed
    # single location. Taco, the cheapest confirmed menu item.
    "TAQ": 600,
    # Upper West Side taqueria (210 West 94th Street); confirmed single
    # location. Cholula chicken tinga taco, the cheapest confirmed
    # menu item.
    "TAQUERIA 86": 995,
    # Chelsea taqueria (139 West 28th Street); the brand has two
    # San Diego-area locations but only this one Manhattan location --
    # Manhattan-only-scope convention. Taco de adobada/asada, the
    # cheapest confirmed menu item.
    "TAQUERIA BY EL PRIETO NYC": 707,
    # Hell's Kitchen taqueria (824 9th Avenue); confirmed single
    # location. Taco, the cheapest confirmed menu item.
    "TAQUERIA CONDESA": 500,
    # East Harlem taqueria (1743 Lexington Avenue); confirmed single
    # location. Cheese quesadilla, the cheapest confirmed non-drink
    # menu item.
    "TAQUERIA GUADALUPE": 750,
    # Washington Heights taqueria (3662 Broadway); confirmed single
    # location. Camaron/lengua taco, the cheapest confirmed menu item.
    "TAQUERIA SAN PEDRO": 525,
    # East Harlem taqueria (2248 1st Avenue); a real 3-location chain
    # (Sunnyside Queens, Bushwick Brooklyn, this East Harlem spot) but
    # only one active Manhattan location -- Manhattan-only-scope
    # convention. Grilled steak taco, the cheapest confirmed menu item.
    "TAQUERIA SANTA FE": 700,
    # East Harlem taqueria (246 East 106th Street); confirmed single
    # location under this exact name (a separate sibling business,
    # "Sol Maya Restaurant," exists at a different East Harlem address
    # but isn't a duplicate of this name). Al pastor/bistec taco, the
    # cheapest confirmed menu item.
    "TAQUERIA SOL MAYA": 475,
    # Inwood taqueria (1630 Saint Nicholas Avenue); confirmed single
    # location -- "La Michoacana" is a generic name shared by many
    # unrelated NYC counters, not a franchise, same category as the
    # dollar-slice shops above. Taco de camaron, the cheapest confirmed
    # non-drink menu item.
    "TAQUERIA Y PALETERIA": 475,
    # Tribeca restaurant (253 Church Street); a real multi-location
    # brand (Capital Region NY, Wildwood NJ, Hyderabad India) but only
    # this one Manhattan location -- Manhattan-only-scope convention.
    # Marinated olives, the cheapest confirmed menu item.
    "TARA KITCHEN": 900,
    # Murray Hill restaurant (384 3rd Avenue); confirmed single
    # location. Greek fries, the cheapest confirmed menu item.
    "TARA ROSE": 1100,
    # Harlem/Morningside Heights restaurant (1034 Amsterdam Avenue);
    # confirmed single location -- a vague secondhand mention of
    # "multiple locations" turned up no specific second address.
    # Tiramisu, the cheapest confirmed menu item.
    "TARTINA": 800,
    # West Village restaurant (253 West 11th Street); confirmed single
    # location. Creme brulee, the cheapest confirmed menu item (cheaper
    # than its French onion soup or BLT sandwich).
    "TARTINE": 1000,
    # Upper West Side restaurant (505 Columbus Avenue); confirmed single
    # location. Suprema de ave entree, the cheapest confirmed menu item.
    "TASCA": 2900,
    # Kips Bay restaurant (102 Lexington Avenue); confirmed single
    # location. Chicken biryani, the cheapest confirmed menu item.
    "TASTE FROM EVEREST": 1999,
    # Garment District restaurant (316 West 36th Street); confirmed
    # single location. Chicken lo mein, the cheapest confirmed menu
    # item.
    "TASTE KITCHEN": 1875,
    # Chinatown food-court stall (447 Broadway); confirmed single
    # location. Build-your-own 3-entree combo with rice and water, the
    # realistic "meal" at a food-court counter.
    "TASTE POINT DIM SUM HOUSE": 1495,
    # Washington Heights deli (4020 Broadway); confirmed single
    # location. "The Gunner" sandwich, the cheapest confirmed menu item.
    "TASTY DELI": 1625,
    # Chinatown dumpling counter (42 Mulberry Street); confirmed single
    # location. Chives and pork boiled dumpling plate (10 pieces), the
    # cheapest confirmed menu item.
    "TASTY DUMPLING": 725,
    # Tribeca sushi restaurant (3 Lispenard Street); confirmed single
    # location. Sushi dinner, the cheapest confirmed menu item.
    "TATAKI": 3000,
    # Lincoln Center restaurant (132 West 65th Street); confirmed single
    # location. Trini doubles, the cheapest confirmed menu item --
    # upscale restaurant, priced like Cafe Boulud/Hangawi/Estela.
    "TATIANA BY KWAME ONWUACHI": 1200,
    # Hell's Kitchen omakase counter (354 West 44th Street); confirmed
    # single location. 13-course lunch omakase, the cheapest confirmed
    # tier -- upscale, priced like Tempura Matsui/Mori.
    "TATSUDA OMAKASE": 7500,
    # NoMad restaurant (47 East 29th Street); confirmed single location.
    # Tavern 29 burger, the cheapest confirmed menu item.
    "TAVERN 29": 1900,
    # West Village restaurant (31 8th Avenue, near Jane Street);
    # confirmed single location. Turkey burger, the cheapest confirmed
    # menu item.
    "TAVERN ON JANE": 2200,
    # Tribeca restaurant (59 Reade Street); confirmed single location.
    # Tavern burger, the cheapest confirmed menu item.
    "TAVERN ON READE": 1695,
    # Lower East Side restaurant (175 Ludlow Street); confirmed single
    # location. Carbonara, the cheapest confirmed menu item.
    "TAVERNA DI BACCO": 3000,
    # Hell's Kitchen restaurant (488 9th Avenue); confirmed single
    # location. Gnocchi or spaghetti with meatballs, the cheapest
    # confirmed menu item.
    "TAVOLA": 2395,
    # Upper East Side restaurant (116 East 60th Street); confirmed
    # single location. Chicken milanese, the cheapest confirmed menu
    # item.
    "TBAR": 3800,
    # West Village restaurant (108 Greenwich Avenue); confirmed single
    # location. Bangers, bacon and beans, the cheapest confirmed menu
    # item.
    "TEA & SYMPATHY": 1995,
    # Greenwich Village boba shop (147 Sullivan Street); confirmed
    # single location. Classic boba tea, the realistic "meal" at a
    # drinks-only counter.
    "TEA ART": 675,
    # East Village boba shop (33 Saint Marks Place); a real multi-city
    # brand (Georgia, Arizona, Florida locations) but only this one
    # Manhattan location -- Manhattan-only-scope convention. Bubble
    # milk tea, the realistic "meal" at a drinks-only counter.
    "TEA LEAF & CREAMERY": 750,
    # Morningside Heights boba shop (2878 Broadway); confirmed single
    # location. Brown sugar milk tea, the realistic "meal" at a
    # drinks-only counter.
    "TEA MAGIC": 800,
    # Chinatown/Lower East Side boba shop (145D Hester Street);
    # confirmed single location. Matcha milk tea with boba, the
    # realistic "meal" at a drinks-only counter.
    "TEADO TEA SHOP": 675,
    # Tribeca restaurant (345 Greenwich Street, a renamed/rebranded
    # business at an address previously known as "Thalay"); confirmed
    # single location. Pad thai noodles, the cheapest confirmed menu
    # item.
    "TEAKWOOD THAI CHOPHOUSE": 2200,
    # Murray Hill tavern (523 3rd Avenue); confirmed single location.
    # Herbed chicken pita sandwich, the cheapest confirmed menu item.
    "TED'S CORNER TAVERN": 2000,
    # East Harlem restaurant (2171 2nd Avenue); confirmed single
    # location. Teddy's burger, the cheapest confirmed menu item.
    "TEDDYS F&B": 1675,
    # Flatiron/Chelsea cafe (107 West 18th Street); confirmed single
    # location. Bacon egg and cheese, the cheapest confirmed menu item.
    "TELEGRAPHE CAFE": 830,
    # Upper West Side restaurant (2672 Broadway); confirmed single
    # location. Chicken souvlaki, the cheapest confirmed menu item.
    "TELIO": 2800,
    # NoMad handroll bar (32 West 28th Street); confirmed single
    # location. 3-handroll set, the realistic "meal" at a handroll
    # counter.
    "TEMAKASE HANDROLL BAR": 2000,
    # Financial District restaurant inside the Beekman Hotel (5 Beekman
    # Street); confirmed single location. Market lettuces, the cheapest
    # confirmed starter -- upscale restaurant.
    "TEMPLE COURT": 2700,
    # Hell's Kitchen kosher sushi restaurant (511 9th Avenue); confirmed
    # single location. Jalapeno bullets, the cheapest confirmed menu
    # item.
    "TEMPURA": 2000,
    # Murray Hill omakase restaurant (222 East 39th Street, 1 Michelin
    # star); confirmed single location. Omakase lunch course, the
    # cheapest confirmed tier -- upscale, priced like Tatsuda
    # Omakase/Mori.
    "TEMPURA MATSUI": 16800,
    # East Village restaurant (121 Saint Marks Place); confirmed single
    # location. Charcuterie board (3 cheeses/meats), the cheapest
    # confirmed menu item.
    "TEN DEGREES": 2800,
    # Inwood restaurant (3864 10th Avenue); confirmed single location.
    # Beef with broccoli dinner combo platter, the cheapest confirmed
    # menu item.
    "TEN TAN CHINESE RESTAURANT": 1450,
    # Harlem restaurant (2923 8th Avenue); confirmed single location.
    # Sesame chicken platter, the cheapest confirmed menu item.
    "TENG DRAGON CHINESE RESTAURANT": 1150,
    # Garment District restaurant (144 West 37th Street); confirmed
    # single location. Beef lagman, the cheapest confirmed menu item.
    "TENGRI TAGH UYGHUR CUISINE": 2099,
    # Flatiron ramen restaurant (25 West 23rd Street); confirmed single
    # location. Tokyo tonkotsu ramen, the cheapest confirmed menu item.
    "TENJOU NEW YORK": 2400,
    # Midtown East/Sutton Place cafe (1069 1st Avenue); confirmed single
    # location. Ham & swiss croissant, the cheapest confirmed menu item.
    "TENPA'S COFFEE": 650,
    # Midtown East restaurant (222 East 51st Street); confirmed single
    # location. Niku udon, the cheapest confirmed menu item.
    "TENSAI": 1698,
    # Chinatown/Little Italy restaurant (119 Baxter Street); confirmed
    # single location. Combination pho, the cheapest confirmed menu
    # item.
    "TENTEN": 1750,
    # East Harlem restaurant (1912 3rd Avenue); a Brooklyn sibling
    # location exists but this is the only Manhattan location --
    # Manhattan-only-scope convention. Chicken & shrimp teriyaki, the
    # cheapest confirmed menu item.
    "TEPPANYAKI ONE": 1369,
    # Midtown East ramen restaurant (159 East 55th Street); confirmed
    # single location. Teppen miso ramen, the cheapest confirmed menu
    # item.
    "TEPPEN RAMEN": 2100,
    # Chelsea restaurant (358 West 23rd Street); confirmed single
    # location. Chimichangas, the cheapest confirmed menu item.
    "TEQUILA CHITO'S MEXICAN GRILL": 2195,
    # Lower East Side coffee shop (41 Essex Street); confirmed single
    # location. Classic coffee omakase, the cheapest confirmed tier --
    # upscale-style coffee bar, priced like Tera's omakase-format peers.
    "TERA NYC": 4500,
    # Midtown East food-hall stall (601 Lexington Avenue); confirmed
    # single location (the building's "153 East 53rd Street" address
    # used by some sources is the same physical building/entrance).
    # Custom grilled chicken bowl, the cheapest confirmed menu item.
    "TERANGA": 1750,
    # East Harlem restaurant (203 East 125th Street); a national chain,
    # but confirmed to have only this one active Manhattan location --
    # Manhattan-only-scope convention. Two-protein bowl (large), the
    # cheapest confirmed menu item.
    "TERIYAKI MADNESS": 2049,
    # Midtown West restaurant (150 West 49th Street); confirmed single
    # location. Chicken teriyaki, the cheapest confirmed menu item.
    "TERIYAKI R US": 1599,
    # Tribeca restaurant (225 West Broadway); confirmed single location.
    # Tagliatelle bolognese, the cheapest confirmed menu item.
    "TERRA": 1900,
    # Chelsea restaurant (124 7th Avenue); confirmed single location.
    # Crispy chicken bowl, the cheapest confirmed menu item.
    "TERRA MEDITERRANIA": 1795,
    # East Village restaurant (518 East 6th Street); confirmed single
    # location. Pad thai, the cheapest confirmed menu item.
    "TERRA THAI": 1400,
    # Financial District restaurant (77 Pearl Street); confirmed single
    # location. Fish sandwich, the cheapest confirmed menu item.
    "TERRACE FISH & CHIPS": 1099,
    # East Harlem restaurant (2131 3rd Avenue); confirmed single
    # location. 5-piece wings special with fries and soda, the cheapest
    # confirmed menu item.
    "TERRIFIC WINGS TACOS 'N' THINGS": 699,
    # Tribeca restaurant (24 Harrison Street); confirmed single
    # location. Korean fried chicken wings, the cheapest confirmed menu
    # item.
    "TERROIR TRIBECA": 2000,
    # Chelsea restaurant inside the Hotel Chelsea (222 West 23rd
    # Street); confirmed single location. Wagyu, the cheapest confirmed
    # food item -- upscale restaurant.
    "TERUKO": 2300,
    # Upper West Side restaurant (349 Amsterdam Avenue); confirmed
    # single location. Burrata, the cheapest confirmed menu item.
    "TESSA": 2100,
    # Hamilton Heights coffee shop (741 Saint Nicholas Avenue, takeout/
    # cash-only); confirmed single location. Bacon egg and cheese
    # breakfast sandwich, the cheapest confirmed menu item.
    "TEXAS STAR COFFEE SHOP": 625,
    # Midtown East/Sutton Place burger restaurant (401 East 50th
    # Street); NJ locations and a planned Brooklyn location exist, but
    # this is the only Manhattan location -- Manhattan-only-scope
    # convention. "Fill'r Up" burger, the cheapest confirmed menu item.
    "TFS BURGER WORKS": 1195,
    # Upper East Side restaurant (1553 2nd Avenue); confirmed single
    # location. Pad thai, the cheapest confirmed menu item.
    "THA PHRAYA": 2000,
    # Upper East Side restaurant (1244 Lexington Avenue); confirmed
    # single location. Pad thai, the cheapest confirmed menu item.
    "THAI @ LEX": 1700,
    # Upper West Side restaurant (128 West 72nd Street); confirmed
    # single location. Pad thai, the cheapest confirmed menu item.
    "THAI 72": 1600,
    # East Harlem restaurant (2021 Lexington Avenue; distinct from the
    # unrelated "BKK New York" at 238 West 56th Street); confirmed
    # single location. Pad thai, the cheapest confirmed menu item.
    "THAI BKK": 1595,
    # Gramercy/East Village restaurant (175 3rd Avenue); confirmed
    # single location. Pad thai, the cheapest confirmed menu item.
    "THAI DELIGHT": 1799,
    # Nolita restaurant (186 Mott Street); confirmed single location.
    # Phat thai, the cheapest confirmed menu item.
    "THAI DINER": 2400,
    # Times Square restaurant (750 8th Avenue, operates online as "Thai
    # Eats Times Square"); confirmed single location. Pad kra pao, the
    # cheapest confirmed menu item.
    "THAI EATS": 1800,
    # Murray Hill restaurant (625 2nd Avenue; the same business
    # operates under the name "Maison Thai" at this address, not a
    # separate second location); confirmed single location. Red curry
    # with jasmine rice, the cheapest confirmed menu item.
    "THAI FOOD NEAR ME": 2199,
    # East Village restaurant (32 East 7th Street); confirmed single
    # location. Pad thai, the cheapest confirmed menu item.
    "THAI FOR THOUGHT": 1800,
    # Midtown restaurant (24 West 56th Street); confirmed single
    # location. Pad thai, the cheapest confirmed menu item.
    "THAI PAVILION": 1900,
    # Upper East Side restaurant (1406 Madison Avenue); confirmed
    # single location. Pad thai, the cheapest confirmed menu item.
    "THAI PEPPERCORN": 1695,
    # Chinatown restaurant (89 Baxter Street); confirmed single
    # location. Pho ga nuong (grilled chicken pho), the cheapest
    # confirmed menu item.
    "THAI SON VIETNAMESE CUISINE": 1850,
    # East Harlem restaurant (166 East 118th Street); confirmed single
    # location. Pad thai, the cheapest confirmed menu item.
    "THAI SUPER": 1595,
    # East Village restaurant (349 East 12th Street); confirmed single
    # location. Pad thai noodle, the cheapest confirmed menu item.
    "THAI TERMINAL": 1695,
    # Gramercy restaurant (219 East 23rd Street); confirmed single
    # location. Pad thai noodles, the cheapest confirmed menu item.
    "THAI TIME": 1600,
    # Flatiron restaurant (5 East 19th Street); confirmed single
    # location. Pad thai, the cheapest confirmed menu item.
    "THAI VILLA": 2000,
    # Lower East Side restaurant (71 Clinton Street); confirmed single
    # location. Pad thai, the cheapest confirmed menu item.
    "THAILICIOUS": 1990,
    # Midtown East food-hall stall, "The Hugh" (601 Lexington Avenue);
    # confirmed single location. Pad thai, the cheapest confirmed menu
    # item.
    "THANK YOU, COME AGAIN": 1600,
    # Garment District/Times Square restaurant, "The Addison" (214 West
    # 39th Street, newly opened sports lounge/supper club); confirmed
    # single location. 28-day dry-aged burger, the cheapest confirmed
    # menu item.
    "The Addison": 2800,
    # Upper East Side restaurant (406 East 64th Street); confirmed
    # single location. Alvin's burger, the cheapest confirmed menu item.
    "THE ALVIN": 1800,
    # Midtown East bakery (122 East 55th Street); confirmed single
    # location. Spinach pie, the cheapest confirmed menu item.
    "THE BAKERY ROOM": 900,
    # Upper East Side restaurant (117 East 60th Street); confirmed
    # single location. Bar Room burger -- sourcing shows some variance
    # ($19-28.50) across delivery platforms vs. the restaurant's own
    # listing; used the restaurant's own OpenTable-listed menu price,
    # the cheapest confirmed figure.
    "THE BAR ROOM": 1900,
    # NoMad restaurant inside the Ritz-Carlton (25 West 28th Street,
    # same building as the separately-run "Bazaar Meat" concept);
    # confirmed single location under this exact name. Croquetas de
    # pollo, the cheapest confirmed menu item -- upscale restaurant.
    "THE BAZAAR DINING ROOM BY JOSE ANDRE": 1400,
    # West Village bar (118 Christopher Street); confirmed single
    # location. "BG's Famous Burger," the cheapest confirmed menu item.
    "THE BEER GARAGE": 1800,
    # Financial District restaurant (55 Stone Street); confirmed single
    # location. "The Bedford Plank Burger," the cheapest confirmed menu
    # item.
    "THE BEDFORD STONE STREET": 2200,
    # Financial District restaurant (150 Water Street); confirmed
    # single location. Chopped cheese hero, the cheapest confirmed menu
    # item.
    "THE BEST OF NEW YORK FOOD": 1495,
    # Murray Hill restaurant (593 3rd Avenue); confirmed single
    # location. Chicken fingers, the cheapest confirmed menu item.
    "THE BLACK SHEEP": 1700,
    # Garment District/Penn Station pub (410 8th Avenue); confirmed
    # single location. Blarney burger, the cheapest confirmed menu item.
    "THE BLARNEY STONE PUB & RESTAURANT": 1600,
    # Midtown East restaurant (1085 2nd Avenue); confirmed single
    # location. Fish & chips, the cheapest confirmed menu item.
    "THE BLASKET": 2000,
    # Hamilton Heights restaurant (1813 Amsterdam Avenue); confirmed
    # single location. Oxtail, the cheapest confirmed menu item.
    "THE BLEU ROOM": 2000,
    # Lower East Side sandwich shop (97 Stanton Street); confirmed
    # single location. Muffuletta, the cheapest confirmed menu item.
    "THE BORING SANDWICH": 1600,
    # East Village/NoHo hotel bar at the Bowery Hotel (335 Bowery, food
    # sourced from the hotel's adjoining "Gemma" kitchen); confirmed
    # single location. Egg sandwich, the cheapest confirmed menu item.
    "THE BOWERY HOTEL BAR": 1800,
    # Theater District tavern (356 West 44th Street); confirmed single
    # location. Brazen nachos, the cheapest confirmed menu item.
    "THE BRAZEN TAVERN": 1700,
    # Garment District cafe (470 7th Avenue); Philly cheesesteak --
    # sourcing shows wide variance ($7.79-$16.84) across platforms;
    # used the mid-range confirmed figure. Confirmed single location.
    "THE BREAD FACTORY CAFE": 1295,
    # Hudson Yards mall brewery taproom/food concession (20 Hudson
    # Yards); confirmed single location. OG chopped cheese empanadas
    # (4 pieces), the cheapest confirmed menu item.
    "THE BRONX BREWERY": 1500,
    # West Village restaurant (552 Hudson Street); confirmed single
    # location. Croque monsieur, the cheapest confirmed menu item.
    "THE C CAFE & WINE": 1900,
    # East Village restaurant (649 East 9th Street); confirmed single
    # location. Tamale, the cheapest confirmed menu item.
    "THE CABINET": 650,
    # Roosevelt Island cafe on the Cornell Tech campus (2 West Loop
    # Road, open to the general public, not an employee-only
    # cafeteria); confirmed single location. Sandwich, the cheapest
    # confirmed menu item.
    "THE CAFE @ CORNELL TECH": 1100,
    # Upper West Side restaurant (949 Columbus Avenue); confirmed single
    # location. "Big Game" nachos, the cheapest confirmed menu item.
    "THE CALAVERAS": 2200,
    # Grand Central Terminal restaurant (15 Vanderbilt Avenue);
    # confirmed single location. Marinated olives, the cheapest
    # confirmed food item.
    "THE CAMPBELL": 900,
    # Midtown East speakeasy inside "The Hugh" food hall (601 Lexington
    # Avenue); confirmed single location. Cheeseburger, the cheapest
    # confirmed menu item.
    "THE BOARDROOM": 3300,
    # Chelsea sports bar (202 9th Avenue); confirmed single location.
    # Grilled chicken Caesar salad, the cheapest confirmed menu item.
    "THE CANUCK": 1600,
    # Upper East Side counter-service Greek restaurant (821 2nd
    # Avenue); confirmed single location. Gyro platter, the cheapest
    # confirmed menu item.
    "THE CASUAL GREEK": 2800,
    # Nolita chai/tea counter (156 Mott Street); confirmed single
    # location. Butter chai plus a vegetable samosa, the realistic
    # "meal" at a tea-and-light-snacks counter.
    "THE CHAI SPOT": 1400,
    # Midtown hotel bar inside The Plaza (768 5th Avenue); confirmed
    # single location, unique to this hotel. Wagyu burger, the
    # cheapest confirmed food item -- upscale hotel bar.
    "THE CHAMPAGNE BAR / THE ROSE CLUB": 4100,
    # Washington Heights coffee shop (3610 Broadway); confirmed single
    # location. Chicken salad toast, the cheapest confirmed menu item.
    "THE CHIPPED CUP": 1799,
    # Lower East Side seafood counter (77 Chrystie Street); confirmed
    # single location. Seafood boil combo, the cheapest confirmed menu
    # item.
    "THE CHUBBY CRAB": 3350,
    # West Village restaurant (420 Hudson Street); confirmed single
    # location. Spaghetti & clams, the cheapest confirmed menu item --
    # upscale seafood restaurant.
    "THE CLAM": 2900,
    # Financial District cafe inside The Cloud One Hotel-Downtown (133
    # Greenwich Street); confirmed single location (the hotel itself,
    # "The Cloud Hotel," isn't a separate restaurant and wasn't priced
    # to avoid double-counting). "The One" signature burger, the
    # cheapest confirmed menu item.
    "THE CLOUD ONE DELI": 1900,
    # Midtown East coffee shop (1314 1st Avenue); confirmed single
    # location. Bacon, egg and cheese sandwich, the cheapest confirmed
    # menu item.
    "THE COFFEE INN": 850,
    # Midtown East diner (214 East 45th Street); confirmed single
    # location. Eggs Benedict, the cheapest confirmed menu item.
    "THE COMFORT DINER": 1600,
    # West Village tavern (50 Commerce Street, chefs Rita Sodi/Jody
    # Williams); confirmed single location. Half roast chicken with
    # fried potatoes, the cheapest confirmed menu item.
    "THE COMMERCE INN": 3200,
    # Lower East Side restaurant inside the Metrograph cinema complex
    # (7 Ludlow Street, a real sit-down public restaurant with
    # reservations, not a theater concession stand); confirmed single
    # location. Spaghetti pomodoro, the cheapest confirmed menu item.
    "THE COMMISSARY AT METROGRAPH": 1800,
    # Chelsea cafe (128 7th Avenue); confirmed single location. Chicken
    # Caesar wrap, the cheapest confirmed menu item.
    "THE COMMONS CHELSEA": 1300,
    # West Village Italian cafe (171 West 4th Street); a same-named
    # cafe also appears in Jersey City, NJ, but that's a different
    # state entirely, not a Manhattan location -- doesn't disqualify
    # under the Manhattan-only-scope convention. Crudo panini, the
    # cheapest confirmed menu item.
    "THE COPPOLA CAFE": 999,
    # Hell's Kitchen restaurant (698 9th Avenue); confirmed single
    # location. General Tso's chicken, the cheapest confirmed menu
    # item.
    "THE CORNER CHINESE RESTAURANT": 1800,
    # East Harlem bar/bistro (32 East 130th Street); confirmed single
    # location. Corner Fries (garlic chili aioli), the cheapest
    # confirmed menu item. ("The Corner Deli / La Esquina Cantina" was
    # excluded as a differently-named row of the 4-location "La
    # Esquina" chain.)
    "THE CORNER LOUNGE": 900,
    # SoHo pizzeria (475 West Broadway, from the Catch Hospitality
    # Group but a distinct, non-duplicated name); confirmed single
    # location. Five Cheese Pizza Rolls, the cheapest confirmed menu
    # item.
    "THE CORNER STORE": 1995,
    # Morningside Heights breakfast spot (3155 Broadway); confirmed
    # single location. All Day Breakfast Egg Sandwich, the cheapest
    # confirmed menu item.
    "THE CRAFTSMAN": 800,
    # SoHo hotel bar inside the Firmdale Crosby Street Hotel (79
    # Crosby Street); confirmed single location, walk-in welcome, not
    # members-only. Grilled Chicken BLT / Croque Monsieur, the
    # cheapest confirmed menu item.
    "THE CROSBY BAR": 1700,
    # Bowery hotel rooftop (50 Bowery, 21st floor); confirmed single
    # location. Small vegetable dumplings, the cheapest confirmed menu
    # item.
    "THE CROWN": 1000,
    # Midtown restaurant/lounge (44 East 32nd Street); confirmed
    # single location, publicly open, not ticket-only. Chicken wings,
    # the cheapest confirmed menu item.
    "THE CUTTING ROOM": 1400,
    # Upper West Side bar (53 West 72nd Street); confirmed single
    # location. 3 Fish/Chicken Tacos, the cheapest confirmed menu
    # item.
    "THE DAKOTA BAR": 1500,
    # Upper West Side bar (450 Amsterdam Avenue); confirmed single
    # location. Hot dog, the cheapest confirmed menu item.
    "THE DEAD POET": 275,
    # Financial District tavern (30 Water Street); confirmed single
    # NYC location (a DC expansion doesn't disqualify under the
    # Manhattan-only-scope convention). Happy-hour chips, the cheapest
    # confirmed menu item.
    "THE DEAD RABBIT": 900,
    # Midtown restaurant (214 West 39th Street); confirmed single
    # location. Loaded Nachos, the cheapest confirmed menu item.
    "THE DEAN NYC": 1500,
    # Hell's Kitchen bar (783 8th Avenue); confirmed single location.
    # Cauliflower Bites, the cheapest confirmed menu item.
    "THE DICKENS": 1900,
    # Meatpacking District dining room inside the RH Guesthouse (55
    # Gansevoort Street, RH's first such property); confirmed single
    # location. Rotisserie Chicken Salad, the cheapest confirmed menu
    # item.
    "THE DINING ROOM / THE CHAMPAGNE & CAVIAR BAR AT RH GUESTHOUSE": 2200,
    # Upper East Side restaurant (1679 3rd Avenue, distinct from
    # unrelated same-named businesses elsewhere); confirmed single
    # location. Mac N' Cheese, the cheapest confirmed menu item.
    "THE DISTRICT": 1200,
    # Upper East Side Indian restaurant (338 East 92nd Street);
    # confirmed single active location (a West Village sibling at 31
    # Cornelia Street no longer operates, per the business's own FAQ
    # page). Naan, the cheapest confirmed menu item.
    "THE DRUNKEN MUNKEY": 400,
    # Harlem restaurant (101 Edgecombe Avenue -- "The Edge Harlem",
    # not the unrelated ticketed Hudson Yards observation deck of the
    # same short name); confirmed single location. Fish & Chips, the
    # cheapest confirmed menu item.
    "THE EDGE": 2000,
    # West Village restaurant at the former Chumley's site (86 Bedford
    # Street); confirmed single location, unique concept. Hokkaido
    # Sardine "Escabeche", the cheapest confirmed menu item.
    "THE EIGHTY SIX": 1900,
    # Midtown restaurant (64 West 48th Street); confirmed single
    # location. Turkey Sandwich, the cheapest confirmed menu item.
    "THE ELGIN": 1600,
    # Upper West Side restaurant (2745 Broadway); confirmed single
    # active location (a former 936 Amsterdam Avenue location is
    # closed, doesn't disqualify). Truffle Fries, the cheapest
    # confirmed menu item.
    "THE ELLINGTON": 1100,
    # Empire Hotel rooftop bar (44 West 63rd Street); confirmed single
    # location. Koreatown Fried Chicken Wings, the cheapest confirmed
    # menu item (tied with Loaded Tots).
    "THE EMPIRE ROOFTOP": 1600,
    # Boutique hotel restaurant (250 5th Avenue, The Fifth Avenue
    # Hotel, Jean-Georges' "Cafe Carmellini"); confirmed single
    # location. Zucchini Blossom Fritti, the cheapest confirmed menu
    # item.
    "THE FIFTH AVENUE HOTEL & CAFE CARMELLINI": 2400,
    # Midtown East hotel restaurant inside the Fitzpatrick Manhattan
    # Hotel (687 Lexington Avenue; the Fitzpatrick Grand Central's own
    # restaurant is separately branded "The Wheeltapper Pub");
    # confirmed single location. Weekday lunch special, the cheapest
    # confirmed menu item.
    "THE FITZ": 1299,
    # Upper East Side bar (1586 York Avenue; a same-named "Five Lamps
    # Tavern" at 2756 Broadway is permanently closed and under
    # different, unrelated ownership); confirmed single location.
    # Chicken Tenders, the cheapest confirmed menu item.
    "THE FIVE LAMPS": 1100,
    # Hell's Kitchen diner (893 9th Avenue); confirmed single
    # location. Bagel with cream cheese, the cheapest confirmed menu
    # item.
    "THE FLAME DINER": 595,
    # Chelsea hotel venue cluster inside the Moxy Chelsea (105 West
    # 28th Street); confirmed single Manhattan location of the Luchini
    # Italian concept (a Las Vegas opening doesn't disqualify under
    # the Manhattan-only-scope convention; priced via Luchini
    # specifically since the shared "Cafe d'Avignon" concept operates
    # at 2 Manhattan Moxy hotels and would otherwise be a
    # multi-location concern). New Yorker pizza slice, the cheapest
    # confirmed menu item.
    "THE FLEUR ROOM / LUCHINI / CAFE D'AVIGNON / LOBBY BAR": 500,
    # Lower East Side restaurant (107 Eldridge Street; an Austin
    # location and a discussed-but-unopened expansion don't
    # disqualify under the Manhattan-only-scope convention); confirmed
    # single current Manhattan location. Fries, the cheapest confirmed
    # menu item.
    "THE FLOWER SHOP": 600,
    # Murray Hill bar (497 3rd Avenue); confirmed single location.
    # House Cut Fries, the cheapest confirmed menu item.
    "THE FLYING COCK": 1100,
    # NoHo restaurant (92 West Houston Street); confirmed single
    # location. House Cut French Fries, the cheapest confirmed menu
    # item.
    "THE FOLLY": 1000,
    # Washington Heights deli (808 West 181st Street); confirmed
    # single location. Honey Turkey Sandwich, the cheapest confirmed
    # menu item.
    "THE FORT WASHINGTON BAKERY AND DELI": 575,
    # West Village bar (165 West 4th Street; a same-named Jersey City
    # bar is a different state entirely, doesn't disqualify); confirmed
    # single active Manhattan location. Cheese 'n Pretzels, the
    # cheapest confirmed menu item.
    "THE FOUR FACED LIAR": 1575,
    # Financial District pub (160 Pearl Street); confirmed single
    # location. French Onion Soup, the cheapest confirmed menu item.
    "THE FULL SHILLING": 600,
    # Flatiron restaurant ("The Gallery by Odo," 17 West 20th Street);
    # confirmed single location. Fried Chicken Wings, the cheapest
    # confirmed menu item.
    "THE GALLERY": 1600,
    # Murray Hill bar (375 3rd Avenue); confirmed single location (a
    # "523 2nd Ave" mention resolved to an unrelated playground, not a
    # second location). Soup of the Day, the cheapest confirmed menu
    # item.
    "THE GEM SALOON": 800,
    # Upper West Side bar (442 Amsterdam Avenue); confirmed single
    # location. Chips and Salsa, the cheapest confirmed menu item.
    "THE GIN MILL": 499,
    # Midtown bar (11 East 36th Street; a Greenwich, CT sibling
    # doesn't disqualify under the Manhattan-only-scope convention);
    # confirmed single Manhattan location. Basket of Kettle Cooked
    # Chips, the cheapest confirmed menu item.
    "THE GINGER MAN": 300,
    # West Village restaurant (314 West 11th Street; unrelated
    # same-named restaurants exist only in Vancouver); confirmed
    # single location. Deviled Eggs, the cheapest confirmed menu item.
    "THE GOLDEN SWAN": 1600,
    # Upper East Side restaurant (1694 Park Avenue); confirmed single
    # location. Crispy Seasoned Fries, the cheapest confirmed menu
    # item.
    "THE GOOD GOOD": 1000,
    # East Village pub (126 1st Avenue); confirmed single location.
    # Pommes Frites, the cheapest confirmed menu item.
    "THE GRAFTON PUBLIC HOUSE": 800,
    # Upper West Side restaurant (854 Amsterdam Avenue); confirmed
    # single location. Buffalo wings, the cheapest confirmed menu
    # item.
    "THE GRAND FEAST": 1000,
    # Upper East Side bar (983 1st Avenue; a Long Island City, Queens
    # location of the same name doesn't disqualify); confirmed single
    # Manhattan location. Pretzel (PM food menu), the cheapest
    # confirmed menu item.
    "THE GREATS OF CRAFT": 650,
    # Hell's Kitchen restaurant (889 10th Avenue; confirmed a
    # different business from the unrelated "Greek Kitchen Gyro
    # Souvlaki" Brooklyn/Queens chain); confirmed single Manhattan
    # location. Dolmades, the cheapest confirmed menu item.
    "THE GREEK KITCHEN": 1200,
    # Financial District restaurant (105 Broad Street); confirmed
    # single location. Greek Salad, the cheapest confirmed menu item.
    "THE GREEN ORGANIC": 799,
    # Midtown East restaurant cluster inside the Seagram Building (99
    # East 52nd Street, Major Food Group); confirmed single location.
    # Chopped Salad (via "The Pool" concept), the cheapest confirmed
    # menu item.
    "THE GRILL / THE POOL": 1900,
    # Financial District pizzeria ("Grotto Pizzeria & Ristorante," 69
    # New Street; unrelated to the Delaware "Grotto Pizza" chain);
    # confirmed single Manhattan location. Cheese pizza slice, the
    # cheapest confirmed menu item.
    "THE GROTTO PIZZA": 350,
    # Lower East Side bar (242 Broome Street; the flagship "The
    # Gutter" bowling alley is in Brooklyn, doesn't disqualify);
    # confirmed single Manhattan location. Garlic Parm Fries, the
    # cheapest confirmed menu item.
    "THE GUTTER L.E.S.": 900,
    # East Village bar (28 Avenue B); confirmed single location.
    # French Fries, the cheapest confirmed menu item.
    "THE HAIRY LEMON": 600,
    # West Village bar (234 Thompson Street, the same corner building
    # as 76 West 3rd Street, operated by "Half Pint on Thompson LLC");
    # confirmed single location. Bavarian Pretzel Bites, the cheapest
    # confirmed menu item.
    "THE HALF PINT / ERNIE'S BAR": 1400,
    # West Village bar (121 West 10th Street; Slowly Shirley is the
    # same building's basement bar, not a second location); confirmed
    # single location. Mac & Cheese Bites, the cheapest confirmed
    # menu item.
    "THE HAPPIEST HOUR": 1000,
    # Flatiron steakhouse (287 Park Ave South / 109 E 22nd Street --
    # the same corner building, UK/international locations don't
    # disqualify under the Manhattan-only-scope convention); confirmed
    # sole USA location. Triple-cooked Beef Fat Fries, the cheapest
    # confirmed menu item.
    "THE HAWKSMOOR": 800,
    # East Village bar (99 1st Avenue); confirmed single location.
    # Boneless Wings, the cheapest confirmed menu item.
    "THE HEADLESS WIDOW": 1600,
    # Washington Heights bar (2867 Broadway); confirmed single
    # location. Heights Bowl / Kale Caesar Salad, the cheapest
    # confirmed menu item.
    "THE HEIGHTS BAR & GRILL": 1200,
    # Lower East Side rooftop bar (145 Bowery, Moxy LES, TAO Group);
    # confirmed single location. Bar snack trio, the cheapest
    # confirmed menu item.
    "THE HIGHLIGHT ROOM": 1400,
    # Washington Heights bar (3604 Broadway); confirmed single
    # location. Deviled Eggs (regular menu price), the cheapest
    # confirmed menu item.
    "THE HONEY WELL": 1000,
    # Upper West Side bar (422 Amsterdam Avenue); confirmed single
    # location. House-Made Potato Chips, the cheapest confirmed menu
    # item.
    "THE HOPTIMIST": 600,
    # Upper East Side restaurant (951 2nd Avenue); confirmed single
    # location. Sweet Potato Fries, the cheapest confirmed menu item.
    "THE HORNY RAM": 1000,
    # Morningside Heights bakery/cafe (1030 Amsterdam Avenue); a true
    # NYC institution, confirmed single location, no other branch.
    # Plain croissant, the cheapest confirmed menu item.
    "THE HUNGARIAN PASTRY SHOP": 242,
    # East Village bar (341 East 9th Street); confirmed single
    # location. ("The Immigrant Tap Room" is the same physical
    # business at the identical address -- one bar with a split
    # beer-side/wine-side, two separate DOHMH registrations -- priced
    # once here, not duplicated.) Greek olives, the cheapest confirmed
    # menu item.
    "THE IMMIGRANT WINE BAR": 600,
    # Midtown restaurant (147 West 40th Street); confirmed single
    # location. Cheddar pull-apart brioche (late-night menu), the
    # cheapest confirmed menu item.
    "THE INDEPENDENT": 1200,
    # Lincoln Square cafe (61 West 62nd Street); confirmed single
    # location, a genuinely different business from "The Independent"
    # above despite the near-identical name. Avocado Toast / Yogurt &
    # Granola, the cheapest confirmed menu item.
    "THE INDEPENDENT CAFÉ": 900,
    # Washington Heights restaurant (3508 Broadway); confirmed single
    # location. Chick Inn Wings bites (3pc), the cheapest confirmed
    # menu item.
    "THE INN BY FUMO": 600,
    # Inwood restaurant (600 West 218th Street); confirmed single
    # location. Truffle Fries, the cheapest confirmed menu item.
    "THE INWOOD FARM": 1150,
    # Financial District bar (17 John Street); confirmed single
    # location. Curry Fries, the cheapest confirmed menu item.
    "THE IRISH AMERICAN": 1200,
    # Flatiron restaurant (38 West 26th Street); confirmed single
    # location. Chef's select oyster (each), the cheapest confirmed
    # menu item.
    "THE IVORY PEACOCK": 400,
    # West Village coffee shop/bakery (31 Carmine Street); confirmed
    # single location. Plain croissant, the cheapest confirmed menu
    # item.
    "THE IVY COFFEE & BAKERY": 375,
    # East Village restaurant (326 East 6th Street); confirmed single
    # location. Edamame / Addictive Cucumber, the cheapest confirmed
    # menu item.
    "THE IZAKAYA": 700,
    # Upper East Side bar (311 East 60th Street); confirmed single
    # location. Black Truffle Popcorn, the cheapest confirmed menu
    # item.
    "THE JEFFREY": 500,
    # Hell's Kitchen restaurant (856 10th Avenue; confirmed unrelated
    # to the Miss Korea / JIN-SUN-MEE floor cluster from an earlier
    # batch despite the matching single-word name); confirmed single
    # location. Vegetable Egg Fried Rice with Egg, the cheapest
    # confirmed menu item.
    "THE JIN": 1200,
    # Hell's Kitchen coffee shop (515 West 47th Street); confirmed
    # single location. Toasted bagel with salted butter, the cheapest
    # confirmed menu item.
    "THE JOLLY GOAT COFFEE BAR": 500,
    # Midtown restaurant (315 West 39th Street); confirmed single
    # location. Wild Mushroom and Ricotta Flatbread / Truffle
    # Parmesan Fries, the cheapest confirmed menu item.
    "THE JOYCE PUBLIC HOUSE": 1200,
    # Midtown East restaurant (329 Lexington Avenue; a same-named bar
    # in Roscoe, NY is a different, unrelated upstate town); confirmed
    # single Manhattan location. Chicken wings, the cheapest confirmed
    # menu item.
    "THE JUNCTION": 950,
    # Midtown restaurant (53 West 36th Street); confirmed single
    # location. French Onion Soup Au Gratin, the cheapest confirmed
    # menu item.
    "THE KEG ROOM": 700,
    # Midtown hotel bar inside the St. Regis New York (2 East 55th
    # Street); confirmed single location. King Cole Burger -- sources
    # ranged $25-36 across different menu snapshots (judged time-drift
    # on a real, confirmed single business rather than a
    # wrong-business risk) -- used the lowest sourced figure.
    "THE KING COLE BAR": 2500,
    # Upper West Side whiskey bar (998 Amsterdam Avenue); confirmed
    # single location. Devilled Eggs, the cheapest confirmed menu
    # item. (Carryover from batch 125 -- that batch's research fork
    # dropped this name from its report entirely without researching
    # it; caught and priced this batch.)
    "THE HAMILTON": 700,
    # Hell's Kitchen beer/convenience spot near Port Authority (625
    # 8th Avenue); confirmed single location. Hot Dog, the cheapest
    # confirmed menu item.
    "THE LAND OF BEER": 299,
    # Restaurant inside Penn Station (1 Penn Plaza); confirmed single
    # location. Roasted Squash Hummus, the cheapest confirmed menu
    # item.
    "THE LANDING": 1500,
    # Historic Hell's Kitchen tavern (626 11th Avenue); confirmed
    # single location. Soup du Jour, the cheapest confirmed menu item.
    "THE LANDMARK TAVERN": 1150,
    # East Village restaurant (231 2nd Avenue); confirmed single
    # location. Crispy Shrimp, the cheapest confirmed menu item.
    "THE LAURELS": 1600,
    # West Village Swiss restaurant (630 Hudson Street); confirmed
    # single location. Raclette / La Salade Fribourgeoise (tied), the
    # cheapest confirmed full dish -- smaller a la carte cheese/
    # charcuterie pieces excluded as add-ons, not full dishes.
    "THE LAVAUX": 1800,
    # Lower East Side coffee shop (72 East 1st Street); confirmed
    # single location. Plain croissant, the cheapest confirmed menu
    # item.
    "THE LAZY LLAMA COFFEE BAR": 400,
    # Upper West Side Italian restaurant (1 West 67th Street);
    # confirmed single location. Arance & Noci antipasto, the
    # cheapest confirmed full dish (a $10 potato side excluded as an
    # add-on, not a dish).
    "THE LEOPARD AT DES ARTISTES": 2600,
    # Upper East Side restaurant/bar (1634 Lexington Avenue);
    # confirmed single location. Empanada, the cheapest confirmed
    # menu item.
    "THE LEXINGTON SOCIAL": 450,
    # Lower East Side ice cream shop (150 East Broadway); confirmed
    # single location. Ice Cream Sandwich, the cheapest confirmed
    # menu item.
    "THE LITTLE ONE": 675,
    # West Village restaurant (90 Bedford Street); confirmed single
    # location (a separately DOHMH-registered "THE LITTLE OWL / CHEF'S
    # ROOM" at the same address is a private event space, not public
    # dining -- skipped). French Toast, the cheapest confirmed menu
    # item.
    "THE LITTLE OWL": 1600,
    # SoHo French bistro (199 Prince Street); confirmed single
    # location. French Onion Soup, the cheapest confirmed menu item.
    "THE LITTLE PRINCE": 1700,
    # South Street Seaport bakery (252 Front Street); confirmed
    # single location. Croissant, the cheapest confirmed menu item.
    "THE LITTLE SHOP": 350,
    # West Village taco counter (246 West 4th Street); confirmed
    # single location. Al Pastor Taco, the cheapest confirmed menu
    # item.
    "THE LITTLE TACO HOUSE": 500,
    # Hotel bar/garden (518 West 27th Street); confirmed single
    # location. Mezze item, the cheapest confirmed menu item.
    "THE LOBBY BAR & GARDEN / CREATURES ROOFTOP / MUSIC FOR A WHILE": 1200,
    # Murray Hill bar (58 East 34th Street); confirmed single
    # location. Homemade Curry Chips, the cheapest confirmed menu
    # item.
    "THE LONG HALL": 1100,
    # Midtown Irish bar (120 West 44th Street); confirmed single
    # location. Sticky Tofu, the cheapest confirmed menu item.
    "THE LONG ROOM": 1400,
    # Nolita cafe/bar (398 Broome Street); confirmed single location.
    # Ham & Cheese Croissant, the cheapest confirmed menu item.
    "THE LOST DRAFT": 750,
    # Upper East Side hotel (28 East 63rd Street); confirmed single
    # location. Price sourced from Majorelle, the hotel's in-house
    # public restaurant (same address) -- the DOHMH row is registered
    # under the hotel's own name, not the restaurant's branded name,
    # same convention as The Mark Restaurant/The Mark Hotel and The
    # Manner/The Otter below. Salade Majorelle, the cheapest confirmed
    # menu item.
    "THE LOWELL": 3600,
    # Walk-up halal/breakfast cart inside Paley Park (3 East 53rd
    # Street); confirmed via its own owner-profile coverage to be
    # unrelated to other similarly-named "Lunch Box" delis elsewhere
    # in the city. Bagel Breakfast Sandwich, the cheapest confirmed
    # menu item.
    "THE LUNCH BOX": 350,
    # Lower East Side / Chinatown coffee shop (113 Madison Street);
    # confirmed single location. Drip Coffee / Babychino (tied), the
    # cheapest confirmed menu item.
    "THE MANDARIN": 400,
    # SoHo hotel (58 Thompson Street); confirmed single location.
    # Price sourced from The Otter, the hotel's in-house public
    # restaurant (same address) -- in-room-dining-only items excluded
    # as guest-only, not public. Extra Thick Rolled Oatmeal, the
    # cheapest confirmed menu item.
    "THE MANNER": 1600,
    # Upper East Side hotel restaurant inside The Mark Hotel (25 East
    # 77th Street); confirmed single location. Buttermilk Pancakes,
    # the cheapest confirmed menu item.
    "THE MARK RESTAURANT": 2500,
    # Hell's Kitchen restaurant (628 10th Avenue); confirmed single
    # location. Deviled Eggs, the cheapest confirmed menu item.
    "THE MARSHAL": 1275,
    # West Village restaurant (99 Bank Street); confirmed single
    # location. Olive, Sweet Pepper and Oregano Focaccia, the
    # cheapest confirmed menu item.
    "THE MARY LANE": 700,
    # Lower East Side bar (269 East Houston Street); confirmed single
    # location. Mix Pickles, the cheapest confirmed menu item.
    "THE MAYFLY": 500,
    # Resolved from an initially-ambiguous name (several Manhattan
    # "Lions"/"Lion" venues exist) by matching the DOHMH row's address
    # (132 1st Avenue) to The Lions Bar & Grill, an East Village
    # corner bar; confirmed single location. Mortadella Sandwich --
    # sourced prices ranged $12-18 across listings (judged time-drift
    # on a real, confirmed single business, same as The King Cole
    # Bar above) -- used the lowest sourced figure.
    "THE LIONS": 1200,
    # Resolved from an initially-ambiguous name (at least two
    # Manhattan restaurants share "Mansion") by matching the DOHMH
    # row's address (1634 York Avenue) to Mansion Diner, an Upper
    # East Side diner since 1945; confirmed single location. Organic
    # Rustic Sourdough Toast, the cheapest confirmed menu item.
    "THE MANSION": 350,
    # Times Square Irish party bar (266 West 47th Street, part of
    # PMac's Hospitality Group alongside other differently-named
    # bars); confirmed single location. Shoestring Fries, the
    # cheapest confirmed menu item.
    "THE MEAN FIDDLER": 1000,
    # Hotel lounge inside the Michelangelo Hotel (152 West 51st
    # Street, Starhotels Collezione); confirmed single location.
    # Crostino Caprese, the cheapest confirmed menu item.
    "THE MICHELANGELO": 1700,
    # Midtown East deli (140 East 52nd Street); confirmed single
    # location. Cream Cheese Bagel, the cheapest confirmed menu item.
    "THE MILL": 235,
    # East Village Irish gastropub, established 2014 (1754 2nd
    # Avenue); confirmed single location. Molten Chocolate Cake / Red
    # Velvet Cake (tied), the cheapest confirmed menu item.
    "THE MILTON": 1000,
    # MoMA-adjacent restaurant's casual Bar Room (commonly addressed
    # as 9 West 53rd Street -- same museum building complex as the
    # DOHMH row's 11 West 53rd Street, treated as the same
    # close-enough case as Moc Mac in an earlier batch); confirmed
    # single Danny Meyer/Union Square Hospitality location. Carrot
    # Rillettes / Tarte Flambee (tied), the cheapest confirmed menu
    # item.
    "THE MODERN": 1500,
    # Irish pub near Penn Station (402 8th Avenue); confirmed single
    # location. Zucchini Sticks, the cheapest confirmed full dish
    # (cheaper soups excluded per the broth-base convention).
    "THE MOLLY WEE PUB": 1495,
    # Washington Heights bar/grill (589 Fort Washington Avenue);
    # confirmed single location. Empanadas, the cheapest confirmed
    # menu item.
    "THE MONKEY ROOM": 880,
    # Lincoln Square bakery/cafe (222 Columbus Avenue); confirmed
    # single location. Plain Bagel, the cheapest confirmed menu item.
    "THE MUFFIN CAFE": 175,
    # Michelin-listed Nolita restaurant (265 Elizabeth Street);
    # confirmed single location. Breads & Spreads, the cheapest
    # confirmed menu item.
    "THE MUSKET ROOM": 1800,
    # Midtown East restaurant (922 3rd Avenue, part of Real McCoy
    # Hospitality Group alongside other differently-named sister
    # venues including The Flying Cock and The Horny Ram, already
    # hand-checked elsewhere in this file); confirmed single location
    # under this exact name. Avocado Smash & Chips, the cheapest
    # confirmed menu item.
    "THE NAKED PIG": 1400,
    # West Village pizza restaurant (626 Hudson Street); confirmed
    # single location. Gemelli Carbonara, the cheapest confirmed menu
    # item.
    "THE NEIGHBORS": 1400,
    # Harlem supper club (271 West 119th Street); confirmed single
    # location. Mac & Cheese, the cheapest confirmed menu item.
    "THE NEPHEW": 1500,
    # West Village restaurant, "The Noortwyck" (289 Bleecker Street);
    # confirmed single location. Seeded Parker House Rolls, the
    # cheapest confirmed menu item.
    "THE NOORT WYCK": 1200,
    # Iconic Tribeca restaurant open since 1980 (145 West Broadway);
    # confirmed single location. Sourdough Toast, the cheapest
    # confirmed named dish (an odd standalone "Banana $5.00" line item
    # was also found but judged too ambiguous to treat as a real menu
    # dish).
    "THE ODEON": 700,
    # "The Office Public House" (1744 2nd Avenue; a differently-named,
    # unrelated speakeasy "The Office NYC" at the Mandarin Oriental is
    # a distinct business under the same TV-show-homage naming trend,
    # not the same brand); confirmed single location under this exact
    # name. French Fries, the cheapest confirmed menu item.
    "THE OFFICE": 500,
    # East Village speakeasy-style sushi counter, reservation-only via
    # Tock (120 Saint Marks Place; a differently-named sibling concept
    # "The Parcels of Mr. Moto" at a different address may share
    # ownership but is a distinct DOHMH-registerable business);
    # confirmed single location under this exact name. Standard
    # Chirashi Don, the cheapest confirmed menu item.
    "THE OFFICE OF MR. MOTO": 2800,
    # Hamilton Heights coffee/home shop, "The Oma Shop I Coffee +
    # Home" (1707 Amsterdam Avenue); confirmed single location. Iced
    # Coffee, the cheapest confirmed item (no baked-goods price was
    # sourceable).
    "THE OMA": 408,
    # Upper West Side cocktail parlor (215 West 75th Street);
    # confirmed single location. Shrimp Dumplings, the cheapest
    # confirmed named menu item.
    "THE OWL'S TAIL": 1600,
    # Historic South Street Seaport institution, est. 1873 (119 South
    # Street); confirmed single location. Mac N Cheese House, the
    # cheapest confirmed menu item.
    "THE PARIS CAFE": 400,
    # West Village gastropub (182 West 4th Street); confirmed single
    # location. Sausage Roll (tied with Welsh Rarebit / Jacket Potato
    # / Corn Ribs), the cheapest confirmed menu item.
    "THE PARKGATE": 1400,
    # Midtown cocktail bar (70 West 36th Street; sister establishment
    # to The Ragtrader / Bo Peep in the same building, different unit
    # -- same pattern as a single address hosting multiple distinct
    # DOHMH-registered dining concepts, same as the Miss Korea/Jin/Sun
    # floor cluster from an earlier batch, not a duplicate
    # registration); confirmed single location. Kale Caesar Salad,
    # the cheapest confirmed menu item.
    "THE PARLOUR ROOM": 1320,
    # Peninsula New York hotel (700 5th Avenue); confirmed single
    # location -- the Peninsula is a global hotel brand, but its
    # in-house Clement restaurant and Gotham Lounge are unique to this
    # property, same convention as other hotel-restaurant entries in
    # this file. Clement Pastry Basket, the cheapest confirmed item
    # across the hotel's venues (the separately DOHMH-registered
    # "Sant Ambroeus" portion of a later combined entry is a known
    # chain and excluded there, unrelated to this entry).
    "THE PENINSULA NEW YORK, CLEMENT/ THE GOTHAM LOUNGE/ PENT TOP": 2200,
    # East Village bar (103 3rd Avenue; a separately DOHMH-registered
    # "THE PENNY FARTHING / LINEN HALL" at the same address is the
    # same business under a co-branded name -- priced once here,
    # skipped as the duplicate). Buffalo Wings, the cheapest confirmed
    # menu item.
    "THE PENNY FARTHING": 800,
    # Upper East Side restaurant (1590 2nd Avenue); confirmed single
    # location. Mac & Cheese, the cheapest confirmed menu item.
    "THE PENROSE": 1200,
    # Vietnamese restaurant, "The Pho Lexington" (788 Lexington
    # Avenue; no confirmed common ownership with the similarly-named
    # "THE PHO 2" below despite near-identical menu pricing --
    # Vietnamese banh mi/pho price points are broadly standardized
    # across many unrelated NYC restaurants); confirmed single
    # location. Banh Mi (any protein), the cheapest confirmed menu
    # item.
    "THE PHO": 1100,
    # Chelsea Vietnamese restaurant (273 8th Avenue; owner confirmed
    # via press coverage as Xiaozhou Qian, also behind Sushi Blossom
    # -- an unrelated business to "THE PHO" above, ruling out the
    # suspicious-name-pattern concern); confirmed single location.
    # Beef Banh Mi, the cheapest confirmed menu item.
    "THE PHO 2": 1100,
    # Midtown sandwich shop (65 West 37th Street); confirmed single
    # location. Turkey and Swiss Sandwich, the cheapest confirmed full
    # dish (a $6.99 lentil soup and $7.00 hummus snack excluded as
    # non-meal items).
    "THE PICNIC BASKET": 1550,
    # Chinatown pizza counter (83 Baxter Street); confirmed single
    # location. Mushroom or Vodka Sauce slice, the cheapest confirmed
    # menu item.
    "THE PIE GUY PIZZA": 525,
    # East Village cocktail bar/restaurant, walk-ins welcome despite
    # the name (509 East 6th Street); confirmed single location. Jerk
    # Fried Chicken Sando, the cheapest confirmed full dish (a $10.00
    # French fries side excluded as a side, not a dish).
    "THE PINEAPPLE CLUB": 2000,
    # West Village pizza shop (176 Bleecker Street); confirmed single
    # location. Old School "NY Cheese" pizza / Mushroom Pizza Red
    # (tied), the cheapest confirmed menu item.
    "THE PIZZA BOX": 1700,
    # Washington Heights espresso bar, opened 2022 (502 West 167th
    # Street); confirmed single location. Latte, the cheapest
    # confirmed menu item.
    "THE PLUG": 400,
    # Ralph Lauren's restaurant, phone-reservation public (not
    # members/customers-only) (1 East 55th Street); confirmed single
    # location -- no other "Polo Bar" restaurant locations found.
    # Pigs In a Blanket, the cheapest confirmed menu item.
    "THE POLO BAR": 1400,
    # Upper East Side bar, open since 2009/2011 (1444 1st Avenue; a
    # sibling Hell's Kitchen location at 637 10th Avenue is confirmed
    # closed, same "closed sibling doesn't disqualify" convention as
    # Max Brenner/Moonlight in earlier batches); confirmed only
    # location now active. Famous Double-Fried Wings (5-piece), the
    # cheapest confirmed full dish (a $9.00 fries side excluded).
    "THE PONY BAR": 1200,
    # Bryant Park's sponsor-branded outdoor lounge, operated year to
    # year by Bryant Park Corporation under periodically-changing
    # sponsor names (41 West 40th Street); confirmed single location
    # matching the DOHMH registration. Classic Grilled Cheese & Tomato
    # Soup, the cheapest confirmed menu item.
    "THE PORCH": 1680,
    # Lower East Side cafe (57 Clinton Street); confirmed single
    # location. Chicken Caesar Wrap, the cheapest confirmed full dish
    # (a lentil soup, protein muffins, and standalone grilled chicken
    # excluded as non-meal/add-on items).
    "THE PROTEIN SHOP": 1700,
    # Upper West Side bar (1717A Broadway); confirmed single location.
    # Wings, the cheapest confirmed menu item.
    "THE QUEEN MAEVE": 1800,
    # Midtown garment-district restaurant, "Bo Peep" (70 West 36th
    # Street; sister establishment to The Parlour Room in the same
    # building, different unit -- see note on that entry); confirmed
    # single location. Mac N Cheese, the cheapest confirmed full dish
    # (a $3 gelato/sorbet scoop excluded as a side).
    "THE RAGTRADER / BO PEEP": 1500,
    # Restored 1924 Murray Hill townhouse cocktail bar (24 East 39th
    # Street; "Raines Law Room" is a brand name used at other,
    # differently-addressed NYC cocktail bars under distinct full
    # names -- no evidence this exact "at The William" location is
    # duplicated elsewhere); confirmed single location under this
    # exact name. Crispy Goat Cheese, the cheapest confirmed menu
    # item.
    "THE RAINES LAW ROOM @ THE WILLIAM": 1600,
    # Hudson Yards restaurant (10 Hudson Yards); confirmed single
    # location. Gilda skewer, a standalone Spanish tapa (not a side or
    # bread-service add-on), the cheapest confirmed menu item.
    "THE RAMBLE": 400,
    # Upper East Side Mexican restaurant (1701 2nd Avenue); confirmed
    # single location. Elote, the cheapest confirmed prepared dish (a
    # flan and tres leches excluded as desserts).
    "THE RED GRILL MEXICAN RESTAURANT": 699,
    # West Village pizzeria (151 Bleecker Street); confirmed single
    # location. Classic Margherita Pizza, the cheapest confirmed menu
    # item.
    "THE RED LION": 1400,
    # Loews Regency Hotel restaurant (540 Park Avenue; the separately
    # DOHMH-registered "Sant Ambroeus" half of this combined entry is
    # the well-known multi-location NYC/Hamptons/Palm Beach/Milan
    # Italian cafe chain -- excluded; only the non-chain Regency Bar &
    # Grill portion priced); confirmed single location for the priced
    # portion. Oat-Currant Scone, the cheapest confirmed menu item.
    "THE REGENCY BAR & GRILL / SANT AMBROEUS": 600,
    # Upper West Side restaurant by Bruce/Eric Bromberg (20 West 72nd
    # Street; unrelated to the Bromberg brothers' separate "Blue
    # Ribbon" chain despite the shared name/owners); confirmed single
    # location under this exact name. Caesar Salad, the cheapest
    # confirmed menu item.
    "THE RIBBON": 1700,
    # TAO Group venue inside the Dream Midtown hotel (210 West 55th
    # Street); confirmed single location -- the brand name "The
    # Rickey" itself has no other locations found. Truffle Parmesan
    # Popcorn (regular menu price, not the $1 happy-hour grilled
    # cheese promo), the cheapest confirmed standing-menu item.
    "THE RICKEY": 700,
    # One-off bar collaboration (Emily Bode / Green River Projects)
    # (102 Bayard Street); confirmed single location. Silver Service
    # Hot Dog, the cheapest confirmed full dish (cheaper snack/side
    # items like potato chips and spiced nuts excluded as add-ons).
    "THE RIVER": 800,
    # Chelsea Peruvian restaurant (160 West 25th Street); confirmed
    # single location. Single empanada, the cheapest confirmed menu
    # item.
    "THE ROSE": 600,
    # Tribeca hotel's cocktail bar, The Django, inside The Roxy Hotel
    # (sourced address "2 Avenue of the Americas" is the hotel's
    # other street frontage/corner from the DOHMH row's 32 White
    # Street -- same building, same corner-building convention as The
    # Hawksmoor in an earlier batch; a third named venue, Paul's
    # Cocktail Lounge, is described as private and not priced);
    # confirmed single location. Mac & Cheese, the cheapest confirmed
    # menu item.
    "THE ROXY HOTEL / THE DJANGO / PAUL'S COCKTAIL LOUNGE": 1800,
    # Hell's Kitchen bar (228 West 47th Street); confirmed single
    # location. Grass-fed beef hot dog, the cheapest confirmed menu
    # item.
    "THE RUM HOUSE": 1000,
    # Iconic single-location Midtown restaurant (150 West 57th
    # Street); confirmed no chain locations. Pickled Vegetables, an a
    # la carte appetizer, the cheapest confirmed single item (a $40
    # prix fixe excluded as not a single-item price).
    "THE RUSSIAN TEA ROOM": 2000,
    # "The Rutherford" sports bar across from Madison Square Garden,
    # part of Host Restaurants group (1 Penn Plaza; DB's exact name
    # has a typo, "The Rutherord," matched here verbatim since the
    # seed script requires an exact string match); confirmed single
    # location under this exact brand. Crispy Deviled Eggs, the
    # cheapest confirmed menu item.
    "The Rutherord": 1400,
    # Lower East Side sandwich shop (115 Eldridge Street); confirmed
    # single location. Mala Tsangwich / Tres Golpes (tied), the
    # cheapest confirmed menu item.
    "THE SANDWICH BOARD": 1550,
    # Midtown East seafood restaurant (160 East 48th Street -- sourced
    # address was 158 East 48th Street, close enough on the same
    # block to be normal source variance per the Moc Mac convention);
    # confirmed single location -- an unrelated same-named restaurant
    # in Yonkers, NY is a different, unconnected listing, not a
    # confirmed chain. Little Neck clam, an a la carte raw-bar item,
    # the cheapest confirmed single item (a $45 prix fixe lunch
    # excluded as not a single-item price).
    "THE SEA FIRE GRILL": 300,
    # Murray Hill restaurant (24 East 39th Street); confirmed single
    # location. Scotch Egg / Welsh Rarebit (tied), the cheapest
    # confirmed a la carte item (a $20 prix fixe excluded).
    "THE SHAKESPEARE": 1600,
    # Upper West Side restaurant (635 Amsterdam Avenue); confirmed
    # single location. Fried Calamari, the cheapest confirmed menu
    # item.
    "THE SHELL": 1700,
    # Lower East Side bar, "The Skinny Bar & Lounge" (174 Orchard
    # Street); confirmed single location. Sliders, the cheapest
    # confirmed menu item.
    "THE SKINNY BAR": 1075,
    # Rooftop bar sourced at 200 West 39th Street, same block/building
    # complex as the DOHMH row's 530 Fashion Avenue (7th Avenue runs
    # the same corridor between 38th and 39th -- same close-enough
    # convention as Moc Mac); confirmed single location. Burrata
    # Bites, the cheapest confirmed menu item.
    "THE SKYLARK": 1800,
    # Hell's Kitchen cafe (796 9th Avenue); confirmed single location.
    # Drip coffee, the cheapest confirmed menu item.
    "THE SOIREE": 400,
    # West Village restaurant (190 West 4th Street); confirmed single
    # location. Smash burger, the cheapest confirmed menu item.
    "THE SPANIARD": 1700,
    # Midtown East restaurant (16 East 52nd Street); confirmed single
    # location. A raw-bar clam, a la carte, the cheapest confirmed
    # single item (same per-piece convention as The Sea Fire Grill).
    "THE SPLENDID": 300,
    # Combo DOHMH registration, two concepts sharing one address (1154
    # 1st Avenue); confirmed single location. Feltman's hot dog
    # (Spotted Dog) and chili dog (Culture in a Bowl) tied at the
    # cheapest confirmed price point.
    "THE SPOTTED DOG / CULTURE IN A BOWL": 1200,
    # East Village restaurant (211 Avenue A, corner of E 13th Street);
    # confirmed single location. Empanadas (2), the cheapest confirmed
    # menu item.
    "THE SPOTTED OWL": 600,
    # Garment District Korean restaurant (307 West 38th Street);
    # confirmed single location. Tofu ssam, the cheapest confirmed
    # menu item.
    "THE SSAM": 1499,
    # Union Square restaurant (116 East 16th Street); confirmed single
    # location. "The Stand Burger," the cheapest confirmed menu item.
    "THE STAND": 2400,
    # The Standard, High Line hotel's in-house biergarten (848
    # Washington Street); confirmed single location -- resolves the
    # "two different Standard Hotel properties" risk flagged in batch
    # 129 (see also THE STANDARD EAST VILLAGE below, a separate
    # property/DB row). Giant Bavarian pretzel, the cheapest confirmed
    # menu item.
    "THE STANDARD BIERGARTEN / THE STANDARD GRILL / THE STANDARD SODA SHOP": 1200,
    # The Standard, East Village hotel's in-house Cafe Standard (25
    # Cooper Square); confirmed single location, a distinct property
    # from the High Line Standard above. Corn dog off the late-night
    # menu, the cheapest confirmed menu item.
    "THE STANDARD EAST VILLAGE": 500,
    # Kips Bay cafe (623 2nd Avenue); confirmed single location.
    # Breakfast burrito, the cheapest confirmed menu item.
    "THE STATION CAFÉ": 699,
    # Theater District restaurant (306 West 44th Street); confirmed
    # single location. Tomato basil bisque, the cheapest confirmed
    # menu item.
    "THE STINGER": 1600,
    # Upper East Side bar (1454 2nd Avenue); confirmed single
    # location. Fries or tater tots, the cheapest confirmed menu item.
    "THE STUMBLE INN": 799,
    # Alphabet City restaurant (133 Avenue C); confirmed single
    # location. BBQ grilled chicken / cubano panini (tied), the
    # cheapest confirmed menu item.
    "THE SUMMIT": 1000,
    # Upper East Side restaurant (1647 2nd Avenue); confirmed single
    # location. French onion soup, the cheapest confirmed menu item.
    "THE SUPPLY HOUSE": 1300,
    # Upper East Side ice cream shop (404 East 73rd Street); confirmed
    # single location. Vanilla bean ice cream, the starting/cheapest
    # confirmed price point.
    "THE SWEET SHOP NYC": 500,
    # Chelsea pub (505 8th Avenue); confirmed single location. French
    # onion soup, the cheapest confirmed menu item.
    "THE TAILOR PUBLIC HOUSE": 800,
    # Upper West Side restaurant (920 Amsterdam Avenue); confirmed
    # single location. Scallion pancake, the cheapest confirmed menu
    # item.
    "THE TANG": 800,
    # Lower East Side restaurant (247 Broome Street); confirmed single
    # location. Marinated mixed olives / papas bravas (tied), the
    # cheapest confirmed menu item.
    "THE TEN BELLS": 500,
    # Hell's Kitchen restaurant (832 8th Avenue); confirmed single
    # location. Guacamole and tortilla chips, the cheapest confirmed
    # menu item.
    "THE THREE MONKEYS": 1500,
    # Upper West Side bar (710 Amsterdam Avenue); confirmed single
    # location. Mozzarella sticks, the cheapest confirmed menu item.
    "THE THROWBACK": 1200,
    # Chelsea cafe (680 8th Avenue); confirmed single location.
    # Doughnut, the cheapest confirmed menu item.
    "THE TIMES EATERY": 425,
    # Chelsea Market bar (75 9th Avenue); confirmed single location.
    # Spiced nuts, the cheapest confirmed menu item.
    "THE TIPPLER": 400,
    # Upper East Side cafe (1669 Lexington Avenue); confirmed single
    # location. Iced coffee, the cheapest confirmed menu item.
    "THE TOWNHOUSE CAFE": 425,
    # Chelsea bar (271 West 23rd Street); confirmed single location.
    # Grilled cheese on Texas toast, the cheapest confirmed menu item.
    "THE TRAILER PARK LOUNGE": 1195,
    # Financial District restaurant inside the iPic Theaters building
    # (11 Fulton Street); confirmed single location and confirmed a
    # standalone restaurant, not gated behind a movie ticket. Buttermilk
    # fried chicken, the cheapest confirmed menu item.
    "THE TUCK ROOM / IPIC THEATERS": 1400,
    # Combo DOHMH registration, two concepts sharing one address (1
    # Howard Street); confirmed single location. Phnom Penh fried
    # chicken, the cheapest confirmed menu item.
    "THE TYGER / SOUTH SOHO BAR": 1800,
    # Upper West Side bar (1207 Amsterdam Avenue); confirmed single
    # location. French fries, the cheapest confirmed menu item.
    "THE U BAR AND GRILL": 840,
    # Upper West Side restaurant (588 Amsterdam Avenue); confirmed
    # single location. Chicken tenders / pigs in a blanket / tater
    # tots / waffle fries / WC sliders (five-way tie), the cheapest
    # confirmed menu item.
    "THE UPSIDE": 600,
    # Washington Heights bar (821 West 181st Street); confirmed single
    # location. French fries, the cheapest confirmed menu item.
    "THE UPTOWN GARRISON": 800,
    # Washington Heights pub (3473 Broadway); confirmed single
    # location, standing menu (not a happy-hour special). Tomato
    # bisque / corn chowder (tied), the cheapest confirmed menu item.
    "THE VALE PUBLIC HOUSE": 1000,
    # Upper West Side diner (517 Columbus Avenue); confirmed single
    # location. Coffee, the cheapest confirmed menu item.
    "THE VIAND": 395,
    # Harlem restaurant inside the Renaissance New York Harlem Hotel
    # (233 West 125th Street); confirmed single location and confirmed
    # a standalone public restaurant, not the separate ticketed
    # historic theater under redevelopment at the same complex. Petite
    # salad, the cheapest confirmed menu item.
    "THE VICTORIA THEATER": 1000,
    # Battery Park waterfront restaurant (sourced "1 Battery Place" vs.
    # the DOHMH row's "10 Battery Place" -- same waterfront complex,
    # normal source variance per the Moc Mac convention); confirmed a
    # genuinely separate, unrelated business from the Times Square
    # Marriott Marquis's similarly-named revolving restaurant; confirmed
    # single location. Fried calamari, the cheapest confirmed menu item.
    "THE VIEW": 1600,
    # Soho bar (12 Spring Street); confirmed single location. Hummus
    # plate, the cheapest confirmed menu item.
    "THE VIG BAR": 1200,
    # West Village cafe (162 West 13th Street); confirmed single
    # location. Macchiato, the cheapest confirmed menu item.
    "THE WALKERS ESPRESSO": 450,
    # The Wallace Hotel's in-house piano bar (242 West 76th Street),
    # same hotel-restaurant naming convention as The Mark; confirmed
    # single location. Truffle potato croquette / Baja chipotle
    # cauliflower tacos (tied), the cheapest confirmed menu item.
    "THE WALLACE LOUNGE": 1800,
    # West Village restaurant (131 Christopher Street); confirmed
    # single location. Shishito peppers, the cheapest confirmed menu
    # item.
    "THE WARREN": 1700,
    # East Village bar (700 East 9th Street); Pernil Romero Sandwich
    # (Berkshire pork shoulder), confirmed via the restaurant's own
    # menu. Confirmed single location.
    "THE WAYLAND": 1500,
    # Hell's Kitchen Tex-Mex spot (736 10th Avenue); Waylon Burger,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "THE WAYLON": 1700,
    # Top of the Rock observation-deck restaurant/bar (30 Rockefeller
    # Plaza); Grilled Cheese, confirmed via the restaurant's own menu.
    # Confirmed single location.
    "The Weather Room": 1400,
    # The Westin New York Grand Central's ground-floor restaurant/bar,
    # THE LCL: Bar & Kitchen (212 East 42nd Street) -- genuinely
    # public, OpenTable-bookable walk-in dining, not a guest-only
    # amenity; Marinated Olives, confirmed via the restaurant's own
    # menu. Confirmed single location.
    "THE WESTIN HOTEL": 800,
    # Grand Central-area Irish pub (141 East 44th Street); The Bare
    # Essential Burger, confirmed via the restaurant's own menu.
    # Confirmed single location.
    "THE WHEELTAPPER": 1300,
    # The Whitby Hotel's (Firmdale) restaurant/bar (18 West 56th
    # Street) -- genuinely public, OpenTable-bookable walk-in dining,
    # not a guest-only amenity; Spiced Butternut Squash Soup, the
    # cheapest confirmed a la carte item, confirmed via the
    # restaurant's own menu. Confirmed single location.
    "THE WHITBY HOTEL": 2000,
    # Chelsea/NoMad restaurant (132 West 27th Street); Fried Chicken
    # Sandwich, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "THE WILSON": 1800,
    # East Village gin house (243 East 14th Street); The Winslow
    # Burger, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "THE WINSLOW": 1700,
    # UWS burger spot (425 Amsterdam Avenue), Stout NYC Hospitality
    # Group; Double Smash Burger, confirmed via the restaurant's own
    # menu. Confirmed single location.
    "THE WOLFE": 2100,
    # Nolita cocktail bar/restaurant (390 Broome Street); Grilled Feta,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "THE WOOLY": 1500,
    # Bowery bar (344 Bowery); Wren Burger, confirmed via the
    # restaurant's own menu. Confirmed single location.
    "THE WREN": 1900,
    # Hell's Kitchen Irish pub (472 9th Avenue); The Yard's Smash
    # Burger, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "THE YARD'S PUB": 2750,
    # East Village burger spot (186 Avenue B); The York Burger,
    # confirmed via the restaurant's own menu. A same-named "The York"
    # exists in Syracuse NY and Los Angeles, but no shared ownership
    # evidence found -- unrelated namesakes. Confirmed single
    # Manhattan location.
    "THE YORK": 900,
    # Greenwich Village Indian street-food counter (112 MacDougal
    # Street); Chicken Malai Roll, confirmed via the restaurant's own
    # menu. Owner also runs Chola/Dhaba/Bhojan/Malai Marke, but those
    # are separate distinct brands, not additional Thelewala locations.
    # Confirmed single location.
    "THELEWALA": 995,
    # UES Thai restaurant (1439 2nd Avenue); Pad Thai, confirmed via
    # the restaurant's own menu. Confirmed single location.
    "THEP": 1800,
    # Greenwich Village cookie shop (166 Bleecker Street); Build Your
    # Own 6 cookies, confirmed via the restaurant's own menu. A second
    # retail location exists in Hicksville, Long Island (outside
    # Manhattan/NYC-area) -- Manhattan-only-scope convention applies,
    # since it's the only Manhattan location.
    "THIN COOKIES": 1100,
    # UES ale house (1644 3rd Avenue); East Side Burger, confirmed via
    # the restaurant's own menu. Confirmed single location.
    "THIRD AVENUE ALE HOUSE": 1595,
    # Greenwich Village coffee shop (240 Sullivan Street); an espresso,
    # the cheapest drink per this project's coffee-shop convention,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "THIRD RAIL COFFEE": 375,
    # East Village omakase counter (208 East 7th Street); Toro
    # Handroll, the cheapest confirmed a la carte item, confirmed via
    # the restaurant's own menu. Confirmed single location.
    "THIRTEEN WATER": 1200,
    # Hell's Kitchen Thai restaurant (789 9th Avenue); Pad Kra Pow,
    # confirmed via the restaurant's own menu. A same-named but
    # unrelated "Thonglor Thai Bistro" exists in Denville, NJ -- no
    # shared ownership evidence found, coincidental naming. Confirmed
    # single Manhattan location.
    "THONGLOR NEW YORK": 1900,
    # Yorkville diner (1746 2nd Avenue); Beef Burger Deluxe, confirmed
    # via the restaurant's own menu. Confirmed single location.
    "THREE DECKER RESTAURANT": 1795,
    # UES restaurant (960 Madison Avenue); Caesar Salad, confirmed via
    # the restaurant's own menu. A second "3 Guys on 96th" location
    # (1381 Madison Ave) existed but is confirmed closed (Yelp) --
    # confirmed single active location.
    "THREE GUYS": 1395,
    # East Village cafe/meditation-studio (5 East 3rd Street); an
    # Americano, the cheapest drink per this project's coffee-shop
    # convention, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "THREE JEWELS": 500,
    # Hell's Kitchen/Theater District Chinese BBQ counter (813 8th
    # Avenue); Grilled Chicken Breast, confirmed via the restaurant's
    # own menu. Confirmed single location.
    "THREE KINGDOMS XITA BBQ": 1400,
    # UWS Shanghainese restaurant (964 Amsterdam Avenue); Pork Soup
    # Dumplings (6), confirmed via the restaurant's own menu. Confirmed
    # single location.
    "THREE TIMES": 1095,
    # SoHo cafe counter inside the Thuma furniture flagship (99 Wooster
    # Street); an oat latte, the cheapest drink per this project's
    # coffee-shop convention, confirmed via the restaurant's own menu.
    # Confirmed single location.
    "THUMA": 550,
    # East Village Korean-fusion restaurant (424 East 9th Street);
    # Edamame Dumpling, confirmed via the restaurant's own menu.
    # Confirmed single location.
    "THURSDAY KITCEHN": 1200,
    # Chelsea tapas restaurant (205 10th Avenue); Patatas Bravas,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TIA POL": 1400,
    # Midtown kosher dairy restaurant (45 East 34th Street, since
    # 2010); Classic Pizza, confirmed via the restaurant's own menu.
    # Confirmed single location.
    "TIBERIAS": 2400,
    # UES Guatemalan/Mayan restaurant (1393A 2nd Avenue); Chiles
    # Rellenos de Pollo, confirmed via the restaurant's own official
    # site (a DoorDash listing shows a higher $21.25 delivery-markup
    # price for the same item -- the restaurant's own site price used
    # per this project's convention). Confirmed single location.
    "TIKAL MAYAN": 1456,
    # UWS tiki bar (517 Amsterdam Avenue); Hot Honey Chicken Sandwich
    # ($5.00, confirmed on the restaurant's own online-ordering menu --
    # all of its fried chicken sandwiches are flat-priced at $5.00).
    # Confirmed single location.
    "TIKI CHICK": 500,
    # Theater District deli/cafe (158 West 44th Street); Turkey Breast
    # Sandwich, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "TIMES DELI & CAFE": 575,
    # Theater District diner (807 8th Avenue); 2 Eggs Any Style (with
    # potatoes and toast), confirmed via the restaurant's own menu.
    # Confirmed single location.
    "TIMES SQUARE DINER & GRILL": 1645,
    # Chinatown restaurant (148 Hester Street); Wonton Noodle Soup,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TIN WONG": 800,
    # Washington Heights tapas restaurant/wine bar (209 Pinehurst
    # Avenue); Patatas con Trufa, the cheapest confirmed tapa,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TINTO TAPAS RESTAURANT & WINE BAR": 1000,
    # Theater District subway-concourse coffee shop; a drip coffee,
    # the cheapest drink per this project's coffee-shop convention,
    # confirmed via the restaurant's own menu. DOHMH's "1627 Broadway"
    # is the same Broadway/50th Street corner as the shop's commonly
    # cited "210 West 50th Street" concourse-entrance address -- same
    # close-enough convention as Moc Mac/The Modern. Confirmed single
    # location.
    "TINY DANCER COFFEE SHOP": 300,
    # Inwood Venezuelan restaurant (501 West 214th Street); Venezuelan
    # Tequenos, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "TINY TAPAS & BITES": 1200,
    # TriBeCa restaurant/bar (135 West Broadway); Meatballs & Cavatelli,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TINY'S & THE BAR UPSTAIRS": 2800,
    # Harlem Latin tapas restaurant (421 Malcolm X Boulevard); Chicken
    # Quesadilla, confirmed via the restaurant's own menu (also
    # operates under the name "Tio's Bistro" at the same address --
    # same business, confirmed via matching address and cuisine across
    # multiple listings). Confirmed single location.
    "TIO LUCA": 1600,
    # Greenwich Village Spanish restaurant (168 West 4th Street);
    # Guacamole & Chips, confirmed via the restaurant's own menu.
    # Confirmed single location.
    "TIO PEPE": 1600,
    # East Village rotisserie-chicken restaurant (250 East 14th
    # Street); a quarter Rotisserie Chicken, the cheapest confirmed
    # item, confirmed via the restaurant's own menu. Confirmed single
    # Manhattan location.
    "TIO PIO": 550,
    # Inwood Dominican restaurant (177 Sherman Avenue); Pechuga
    # Empanizada (breaded chicken), confirmed via the restaurant's own
    # menu. Confirmed single location.
    "TIPICO56": 1599,
    # NoMad sandwich/bar spot (37 East 28th Street); Chicken Parmesan
    # Sandwich, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "TIPSY NOMAD": 1200,
    # Midtown East sports bar (1003 2nd Avenue); 12 Jumbo Grilled
    # Wings, confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TIPSY TURTLE": 1500,
    # Lower East Side Thai restaurant (213 East Broadway); Pad Thai,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TIPTARA THAI": 1595,
    # Penn Station-area Irish pub (254 West 31st Street); Fish and
    # Chips, confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TIR NA NOG": 2300,
    # Washington Heights bakery (1493 Saint Nicholas Avenue); a Tres
    # Leches slice, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "TITAS CAKE CORP": 500,
    # East Village empanada counter (130 East 7th Street); a corn
    # empanada (Carne Mechada), confirmed via the restaurant's own
    # menu. Confirmed single location.
    "TITI'S EMPANADAS": 400,
    # Financial District Irish pub (77 Fulton Street); Shepherd's Pie,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TJ BYRNES": 1995,
    # Morningside Heights bar/restaurant (3157 Broadway, ~20 years in
    # the neighborhood); Toast Beef Burger, confirmed on the
    # restaurant's own ordering page (a DoorDash listing showed a
    # higher, delivery-marked-up figure for the same item -- own-site
    # price used per this project's convention). Confirmed single
    # location.
    "TOAST": 1900,
    # Flatiron toast/cafe chain (445 5th Avenue); Avocado Smash Toast,
    # confirmed via the restaurant's own menu. A 65+-location national
    # franchise, but this is its only Manhattan location (opened 2025)
    # -- Manhattan-only-scope convention applies.
    "TOASTIQUE": 1700,
    # Chinatown-area Korean restaurant (96 Bowery); Seafood Soon Tofu,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TOFU TOFU": 1999,
    # Midtown wagyu restaurant (37 West 37th Street); Wagyu Don, the
    # cheapest confirmed a la carte item, confirmed via the
    # restaurant's own menu. Confirmed single location.
    "TOGYUSHI": 3500,
    # Onigiri sando counter (177 Lafayette Street); a Kani-Yuzu-Crunch
    # or Chicken Karaage Onigiri Sando (tied), confirmed via the
    # restaurant's own menu. Confirmed single location.
    "TOKIODELIC": 1000,
    # UES sushi/omakase restaurant (1022 Madison Avenue); a tuna
    # avocado roll, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "TOKUGAWA": 1400,
    # Greenwich Village omakase/record bar (127 MacDougal Street); the
    # 7-course Omakase, the only menu option per the restaurant's own
    # FAQ, same tasting-menu-only convention as Mori/Studio 151.
    # Confirmed single location.
    "TOKYO RECORD BAR": 8800,
    # East Village taiyaki counter (9 Saint Marks Place); a Classic Red
    # Bean Taiyaki, the cheapest confirmed item, confirmed via the
    # restaurant's own menu. Confirmed single location.
    "TOKYO TAIYAKI": 595,
    # Murray Hill Spanish restaurant (6 East 36th Street); Spanish
    # Croquetas, the cheapest confirmed item, confirmed via the
    # restaurant's own menu. Confirmed single location.
    "TOLEDO": 1295,
    # Chinatown/Lower East Side restaurant (28 Canal Street); Salt &
    # Pepper Tofu, the cheapest confirmed item, confirmed via the
    # restaurant's own menu. Confirmed single location.
    "TOLO": 1470,
    # Morningside Heights diner (2880 Broadway), the "Seinfeld" diner;
    # a Cheeseburger, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "TOM'S RESTAURANT": 875,
    # UWS sandwich shop (930 Columbus Avenue); a San Daniele sandwich,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TOMAS SANDWICH SHOP": 1650,
    # Midtown East jazz club/izakaya (239 East 53rd Street); Okonomiyaki,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TOMI JAZZ": 1800,
    # Chinatown/Lower East Side Galician tapas restaurant (192 Grand
    # Street); Patatas Bravas, the cheapest confirmed tapa, confirmed
    # via the restaurant's own menu. Confirmed single location.
    "TOMINO - TABERNA GALLEGA": 1100,
    # Flatiron chain-brand cafe/market (551 5th Avenue); Chicken
    # Tortilla Soup, confirmed via the restaurant's own menu. Confirmed
    # only one NYC location despite being a national brand.
    "TOMMY BAHAMA RESTAURANT & BAR": 600,
    # SoHo sushi restaurant (172 Thompson Street); Spicy Snow Crab
    # Roll, confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TOMO21 SUSHI": 2100,
    # East Village juice bar (75 East 4th Street); a single-ingredient
    # juice (Greens/Grapefruit/Pineapple/Celery), confirmed via the
    # restaurant's own menu. Confirmed single location.
    "TOMS JUICE": 800,
    # Midtown ramen restaurant (13 West 36th Street); Tokyo Ramen,
    # confirmed via the restaurant's own Toast ordering page. Real
    # Japan/LA/Brooklyn chain, but this is its only Manhattan location
    # -- Manhattan-only-scope convention, same logic as Toastique,
    # Mastro's Steakhouse.
    "TONCHIN NEW YORK": 2300,
    # Chinatown rice-noodle counter (83 Bayard Street); plain rice
    # noodle, confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TONII'S RICE NOODLE": 450,
    # Lower East Side wing spot (109 Eldridge Street); 6 wings,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TOP WINGS": 1125,
    # Midtown West ramen restaurant (366 West 52nd Street); Toribro
    # Paitan, confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TORIBRO RAMEN": 1800,
    # Little Italy/Nolita Japanese restaurant (292 Elizabeth Street);
    # Shio Ramen, the cheapest non-omakase item, confirmed via the
    # restaurant's own menu. Confirmed single location.
    "TORIEN": 1800,
    # Lower East Side Japanese restaurant (178 Stanton Street); Curry
    # Udon lunch special, confirmed via the restaurant's own menu.
    # Confirmed single location.
    "TORIYA": 1000,
    # West Village yakitori restaurant (282 Bleecker Street); Yakitori
    # Don/Tokusei Don, confirmed via the restaurant's own menu.
    # Confirmed single location.
    "TORIZAKU": 1750,
    # Washington Heights creperie (4767 Broadway); a classic crepe,
    # confirmed via the restaurant's own menu. Other Tornado Crepes
    # locations are in Bushwick/Ridgewood (Brooklyn/Queens, outside
    # Manhattan) -- Manhattan-only-scope convention.
    "TORNADO CREPES": 1050,
    # UWS sushi counter (103 West 70th Street); Yellowtail
    # Scallion/Philadelphia Roll, confirmed via the restaurant's own
    # menu. Confirmed single location.
    "TORO 7 SUSHI": 750,
    # FiDi cocktail bar with a real food menu (15 Stone Street);
    # Quesadilla, confirmed via the restaurant's own Toast ordering
    # page at $15.00 -- a follow-up check found other listings up to
    # $17.60 (delivery-platform markup), used the lower own-site
    # figure, same own-site-over-delivery-markup convention as Toast
    # (batch 133). Confirmed single location.
    "TORO LOCO": 1500,
    # UWS Mexican restaurant (2002 Amsterdam Avenue); Chilaquiles,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TORTILLERIA ROSTICERIA EL GUERRERENSE": 1260,
    # Midtown East Italian restaurant (143 East 49th Street); Insalata
    # Cesare, confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TOSCANA 49": 1600,
    # Murray Hill Korean ginseng-chicken-soup restaurant (14 East 33rd
    # Street); Dweji Gukbab (pork soup), confirmed via the restaurant's
    # own menu. Confirmed this is the Tosokchon brand's only US
    # location.
    "TOSOKCHON NYC": 2200,
    # NoMad Japanese restaurant (36 West 26th Street); a 3-roll set,
    # confirmed via the restaurant's own menu. A separate "Cospa Ramen"
    # value menu at the same address is a different concept, not used.
    # Confirmed single location.
    "TOWA": 2100,
    # East Village diner (696 2nd Avenue); single egg sandwich,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TOWNHOUSE DINER": 650,
    # Midtown East bar-kitchen (236 East 58th Street); single egg
    # sandwich, a real food item (not a drink), confirmed via the
    # restaurant's own menu. Confirmed single location.
    "TOWNHOUSE OF NY": 500,
    # Midtown West bubble-tea shop (330 West 58th Street); TP Egg Cake,
    # a food item (not a bubble-tea drink), confirmed via the
    # restaurant's own menu. Large chain, but confirmed only one NYC
    # store.
    "TP TEA": 750,
    # FiDi deli (22 Beaver Street); egg & cheese sandwich, confirmed
    # via the restaurant's own menu. Confirmed single location.
    "TRADER'S EXPRESS DELI": 425,
    # UES diner (1079 1st Avenue); 2 eggs any style, confirmed via the
    # restaurant's own menu. Confirmed single location.
    "TRAMWAY DINER": 1325,
    # Lower East Side outpost of the Rome-founded Trapizzino chain (144
    # Orchard Street); the signature trapizzino sandwich, confirmed via
    # the restaurant's own menu. Confirmed only one NYC location.
    "TRAPIZZINO": 975,
    # Chelsea Italian restaurant (481 8th Avenue); Caesar Salad,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TRATTORIA BIANCA": 1100,
    # UWS Italian restaurant (625 Columbus Avenue); Cesare Insalata,
    # confirmed via the restaurant's own menu. A rebrand of "Pesce &
    # Pasta" at the same address, not a chain issue. Confirmed single
    # location.
    "TRATTORIA IL GUSTO": 1400,
    # West Village Italian restaurant (262 Bleecker St Bsmt & 1/Fl);
    # Caesar Salad, confirmed via the restaurant's own menu. Confirmed
    # single location -- a different, unrelated business from Trattoria
    # Il Gusto above despite the similarly generic Italian name.
    "TRATTORIA PESCHE PASTA": 1200,
    # East Harlem Italian restaurant (173 East 99th Street); a lunch
    # special, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "TRATTORIA PIACERE MIO": 1249,
    # Midtown West Italian restaurant (254 West 47th Street);
    # Minestrone, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "TRATTORIA TRE COLORI": 1200,
    # Flatiron outpost of the Bronx-founded Zero Otto Nove chain (15
    # West 21st Street); Pizza Napoletana, confirmed via the
    # restaurant's own menu. Other locations are in the Bronx/Armonk/
    # Tuckahoe NY (outside Manhattan) -- this is its only Manhattan
    # location, Manhattan-only-scope convention.
    "TRATTORIA ZERO OTTO NOVE II": 1900,
    # Chelsea cafe/bar (457 6th Avenue); Smoked Salmon Cornetto,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TRAVELERS POETS & FRIENDS": 1200,
    # Lower East Side Italian restaurant (173 Ludlow Street); Grilled
    # Bread Scarpetta, confirmed via the restaurant's own menu.
    # Confirmed single location.
    "TRE": 1300,
    # Greenwich Village Italian restaurant (548 LaGuardia Place);
    # Burrata Pizza lunch item, confirmed via the restaurant's own menu.
    # Now rebranded "3 Giovani" at the same address, same business.
    # Confirmed single location.
    "TRE GIOVANI": 1800,
    # Tribeca Italian restaurant (61 Reade Street); Penne al
    # Pesto/Vodka, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "TRE SORELLE": 1995,
    # Battery Park City co-located bar/restaurant (301 South End
    # Avenue); Crispy Chicken Wings (7pc), confirmed via the
    # restaurant's own menu. Confirmed single location.
    "TREADWELL PARK / BLACK HOUND": 1900,
    # UWS Mexican taco counter (2017 Amsterdam Avenue); a taco,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TRES COLORES MEX": 450,
    # Chinatown diner (22 Chatham Square); two eggs with bacon
    # sandwich, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "TRIA DINER": 650,
    # Tribeca bagel shop (374 Canal Street); plain bagel, confirmed via
    # the restaurant's own menu. Confirmed single location.
    "TRIBECA BAGELS": 125,
    # FiDi bar/restaurant (115 Broadway); soup of the day, confirmed
    # via the restaurant's own menu. Confirmed single location.
    "TRINITY PLACE BAR & RESTAURANT": 1200,
    # Inwood Mexican taco counter (147 Post Avenue); a taco, confirmed
    # via the restaurant's own menu. Confirmed single location.
    "TROCITOS DE MEXICO": 450,
    # East Harlem rotisserie-chicken counter (2419 2nd Avenue); 1/4
    # chicken plain, confirmed via the restaurant's own menu (verified
    # directly: a rice-and-beans combo of the same item is $6.00,
    # corroborating the plain $2.50 figure as real rather than a
    # fabrication). Confirmed single location.
    "TROPICAL GRILL": 250,
    # UWS rotisserie-chicken counter (953 Amsterdam Avenue); a lunch
    # special (1/4 chicken, rice, beans), confirmed via the
    # restaurant's own menu. Confirmed single location.
    "TROPICAL SENSATION": 600,
    # Washington Heights Spanish/Dominican restaurant (3771 Broadway);
    # a lunch special, confirmed via the restaurant's own menu.
    # Confirmed single location.
    "TROPICAL SPANISH CUISINE": 500,
    # UWS ice cream shop (975 Columbus Avenue); a single-dip cone,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TRUDY'S ICE CREAM": 600,
    # Trump Tower grab-and-go counter (725 5th Avenue); Tower Burger,
    # confirmed via allmenus (matches the restaurant's own posted
    # pricing). A distinct food-serving concept from the hotel's
    # "Trump Bar"/"45 Wine and Whiskey" at the same address (skipped
    # separately for drinks-only pricing). Confirmed single location.
    "TRUMP CAFE & GRILL": 1225,
    # Inwood gastropub (4740 Broadway); Tomato Soup Bowl, the cheapest
    # confirmed named food item, via the restaurant's own Toast
    # ordering page. Confirmed single location.
    "TRYON PUBLIC HOUSE": 1000,
    # Harlem Ethiopian/Middle Eastern restaurant (763 Saint Nicholas
    # Avenue); Injera Chips, the cheapest confirmed named food item
    # (not the $4 Cafe Latte drink), corroborated across several
    # listings. Confirmed single location.
    "TSION CAFE & BAKERY": 800,
    # Tribeca kaiseki-inspired omakase counter (11 Park Place); its
    # single 18-20 course tasting menu, confirmed via press coverage
    # and the restaurant's own site. Confirmed single location, same
    # omakase-only convention as Mori ($125), Mitani ($700).
    "TSUBAME": 25000,
    # Lenox Hill seafood/sushi bistro (354 East 66th Street); Spicy
    # Tuna Roll, the cheapest confirmed named roll, confirmed via
    # multiple menu listings. Confirmed single location.
    "TSUBOMI": 1050,
    # East Village Michelin-starred kaiseki counter (228 East 10th
    # Street); its single 12-course Chef's Seasonal Tasting Menu,
    # confirmed via the restaurant's own listing. Confirmed single
    # location, same omakase-only convention as Tsubame.
    "TSUKIMI": 25000,
    # Midtown East izakaya (357 East 50th Street); its 6-course
    # omakase, the only dining format offered, confirmed via multiple
    # listings. Confirmed single location.
    "TSUKUSHI": 6600,
    # Midtown udon brasserie (64 West 48th Street); Chicken Udon, the
    # cheapest confirmed udon bowl, confirmed via the restaurant's own
    # menu. A real multi-location Japan/US chain, but its Union Square
    # Manhattan sibling is confirmed permanently closed, leaving this
    # as the only active Manhattan location.
    "TSURUTONTAN UDON NOODLE BRASSERIE": 2100,
    # Midtown East sushi restaurant (210 East 44th Street); Avocado
    # Roll, the cheapest confirmed named roll, confirmed via the
    # restaurant's own menu. Confirmed single location.
    "TSUSHIMA": 750,
    # Washington Heights Venezuelan cachapa counter (4195 Broadway,
    # "Tu Cachapa Inc"); a build-your-own cachapa, the cheapest
    # confirmed named item, confirmed via the restaurant's own menu. A
    # separately incorporated business from Tu Cachapa y Mas below
    # (different corporate entity, different website) despite the
    # similar generic Venezuelan-food name -- not a shared-ownership
    # cluster. Confirmed single location.
    "TU CACHAPA": 750,
    # Washington Heights Venezuelan/Dominican counter (1573 Saint
    # Nicholas Avenue, "Tu Cachapa Y Mas Inc"); an empanada, the
    # cheapest confirmed named item, confirmed via the restaurant's own
    # menu. See note on Tu Cachapa above re: separate ownership.
    # Confirmed single location.
    "TU CACHAPA Y MAS": 289,
    # Washington Heights Latin American restaurant (1579 Saint
    # Nicholas Avenue); "Two Hits" breakfast combo, confirmed via the
    # restaurant's own ordering page -- this is the same business as
    # "Tu Cocina Latina" (confirmed only one location, same address,
    # via the brand's own locations page), just a rebranded display
    # name. Confirmed single location.
    "TU COCINA RESTAURANT": 1118,
    # Washington Heights Latin American bowl counter (1635 Saint
    # Nicholas Avenue); the Chiki Bowl, the cheapest confirmed named
    # item, confirmed via the restaurant's own Toast ordering page.
    # Confirmed single location.
    "TU GUSTO": 799,
    # Washington Heights Dominican restaurant (3881 Broadway); Lomo
    # Saltado, the cheapest confirmed full dish (cheaper than its
    # fajita/rotisserie items), confirmed via the restaurant's own
    # menu. Confirmed single location.
    "TU SABOR LATINO": 1095,
    # Inwood tavern (4946 Broadway); French Onion Soup, the cheapest
    # confirmed named food item, confirmed via the restaurant's own
    # Toast ordering page. Confirmed single location.
    "TUBBY HOOK TAVERN": 1100,
    # Greenwich Village upscale Italian restaurant (643 Broadway);
    # Spaghetti Pomodoro, the cheapest confirmed primi, confirmed via
    # the restaurant's own menu (part of NYC Restaurant Week).
    # Confirmed single location. Priced as genuinely cheapest item
    # regardless of the restaurant's upscale tier, same convention as
    # Campagnola, Cafe Boulud.
    "TUCCI": 3100,
    # Midtown East steakhouse (45 Tudor City Place); Fried Calamari,
    # the cheapest confirmed named appetizer, confirmed via the
    # restaurant's own menu. Confirmed single location.
    "TUDOR CITY STEAKHOUSE": 2295,
    # Midtown East diner/market cafe at 5 Tudor City Place (also
    # listed as "Tudor Cafe"/"Tudor City Cafe," same address); a
    # build-your-own bagel, the cheapest confirmed named food item,
    # confirmed via multiple menu listings. Confirmed single location.
    "TUDOR MINI MARKET CAFE": 200,
    # West Village Thai restaurant (3 Greenwich Avenue); its $9 lunch
    # special (entree + appetizer + salad + drink), confirmed via
    # multiple listings. Confirmed single location.
    "TUE THAI FOOD": 900,
    # Harlem Mexican restaurant (2798 8th Avenue); Chilaquiles Con 2
    # Huevos, the cheapest confirmed full dish, confirmed via the
    # restaurant's own menu. Confirmed single location.
    "TULCIMEXICO RESTAURANT": 1495,
    # Inwood Mexican restaurant (3861 10th Avenue, in business 48
    # years); 3 Bistec Tacos, the cheapest confirmed named item,
    # confirmed via the restaurant's own menu. No confirmed shared
    # ownership with Tulcingo Del Valle below -- both are independently
    # owned despite the shared "Tulcingo" town-name branding (a common
    # unrelated naming pattern for Mexican restaurants named after the
    # town Tulcingo de Valle, Puebla). Confirmed single location.
    "TULCINGO AZTECA": 750,
    # Hell's Kitchen Mexican restaurant (665 10th Avenue, opened 2001
    # by Jesus and Irma Verdejo); Chalupas Con Carne (5), the cheapest
    # confirmed named item, confirmed via the restaurant's own menu.
    # See note on Tulcingo Azteca above re: separate, unrelated
    # ownership. Confirmed single location.
    "TULCINGO DEL VALLE": 895,
    # Hell's Kitchen Peruvian restaurant (689 9th Avenue); Empanadas,
    # the cheapest confirmed named item, confirmed via the restaurant's
    # own menu. Confirmed single location.
    "TUMI": 1000,
    # Washington Heights Thai restaurant (561 West 169th Street); Pad
    # Thai, confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TUNG THONG THAI RESTAURANT": 1695,
    # East Village Michelin-starred contemporary American restaurant
    # (536 East 5th Street); its cheapest small plate (Egg/Broccoli/
    # Rice, all $15), confirmed via the restaurant's own menu.
    # Confirmed single location.
    "TUOME": 1500,
    # Hell's Kitchen Mediterranean/Turkish restaurant (604 9th Avenue);
    # Falafel Sandwich, the cheapest confirmed full sandwich item,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TURCO": 1450,
    # Hell's Kitchen Turkish restaurant (631 9th Avenue); Lentil Soup,
    # the cheapest confirmed named food item, confirmed via the
    # restaurant's own menu. Confirmed single location.
    "TURKISH CUISINE": 1095,
    # West Village Turkish wine bar (323 West 11th Street); Kasarli
    # Tost, a hot sandwich, confirmed via the restaurant's own menu.
    # Confirmed single location.
    "TURKS & FROGS": 700,
    # Hell's Kitchen Turkish restaurant (310 West 53rd Street); Red
    # Lentil Soup, the cheapest confirmed named food item, confirmed
    # via the restaurant's own menu. Confirmed single location.
    "TURKUAZ": 1200,
    # NoMad sports bar with a real kitchen menu (119 East 27th Street);
    # Corn Fritters, the cheapest confirmed named food item, confirmed
    # via the restaurant's own menu. Confirmed single location.
    "TURNMILL": 600,
    # Midtown East tavern (975 2nd Avenue); Classic Caesar Salad, the
    # cheapest confirmed full dish (cheaper than sides like Smoked
    # Olives/Tavern Fries), confirmed via the restaurant's own Toast
    # ordering page. Confirmed single location.
    "TURTLE BAY TAVERN": 1600,
    # Greenwich Village Middle Eastern restaurant (56 MacDougal
    # Street); Shakshuka, the cheapest confirmed named dish with a
    # precise sourced price, confirmed via multiple menu listings.
    # Confirmed single location.
    "TWELVE CHAIRS": 1900,
    # NoHo Korean fried chicken counter (250 Broome Street); Snowman
    # Rice Cake Gangjung, the cheapest confirmed named food item,
    # confirmed via DoorDash's own posted menu. Confirmed single
    # location.
    "TWIG'M": 950,
    # Columbus Circle Southeast Asian restaurant (10 Columbus Circle);
    # Banh Khot, the cheapest confirmed regular-menu dish (excluding a
    # temporary Restaurant Week deal), confirmed via the restaurant's
    # own menu. Confirmed single location. Priced as genuinely cheapest
    # item regardless of upscale tier, same convention as Tucci.
    "TWIN TAILS": 3200,
    # East Village Chinese/Asian-fusion restaurant (110 1st Avenue,
    # despite the "Lounge" name); Cucumber Salad w/ Garlic Sauce, the
    # cheapest confirmed named food item, confirmed via the
    # restaurant's own Toast ordering page -- a real food menu, not a
    # drinks-only lounge. Confirmed single location.
    "TWILIGHT LOUNGE": 1000,
    # UWS Vietnamese restaurant (426 Amsterdam Avenue); Fresh Summer
    # Roll, the cheapest confirmed named main-dish-category item,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TWO WHEELS": 1095,
    # Chelsea Basque/Spanish tapas restaurant (240 9th Avenue);
    # Kroketas, the cheapest confirmed named food item (excluding plain
    # olives), confirmed via the restaurant's own menu. Confirmed
    # single location.
    "TXIKITO": 500,
    # Four Seasons Hotel bar/lounge (57 East 57th Street); Marcona
    # Stuffed Olives, the cheapest confirmed named food item, confirmed
    # via multiple menu listings -- a genuine walk-in-welcome hotel bar
    # with a real food menu, not guest-only, same public-access
    # convention as MO Lounge (batch 78). Confirmed single location.
    "TY BAR": 1000,
    # Chelsea Greek restaurant (209 7th Avenue); a Souvlaki (Chicken
    # Breast Skewer/Grilled Halloumi/Pork Shoulder, all $16), the
    # cheapest confirmed full dish (cheaper items like Tziki Tzatziki
    # and Side of Fries are sides/dips, not standalone meals),
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "TZIKI": 1600,
    # Koreatown udon restaurant (43 West 32nd Street); Plain Udon,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "UDON LAB": 1600,
    # East Village udon restaurant (11 Saint Marks Place); Spicy Tuna
    # Don, confirmed via the restaurant's own menu. Confirmed single
    # location.
    "UDON ST MARKS": 1375,
    # UES ice-cream-shop-by-day/speakeasy-bar-by-night (1707 2nd
    # Avenue); a single scoop of ice cream, a real food item, confirmed
    # via the restaurant's own menu. Confirmed single location.
    "UES.": 500,
    # UES omakase counter (238 East 60th Street); its 10-course lunch
    # omakase, the only dining format offered, confirmed via the
    # restaurant's own site. A second location is reportedly planned
    # but not yet open; only one established location currently.
    "UKA OMAKASE": 3800,
    # NoMad Italian restaurant (4 West 28th Street); Mortadella con
    # Pistacchio, confirmed via a direct fetch of the restaurant's own
    # menu (an exact item price, not a vague "starting at" range).
    # Confirmed single location.
    "ULIVO": 1000,
    # East Village Asian restaurant (152 2nd Avenue); Scallion Pancake,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "ULUH": 700,
    # West Village sushi counter (50 Greenwich Avenue); a
    # Cucumber/Avocado Roll, confirmed via the restaurant's own-site
    # price of $4.95 (vs. $5.95-$6.95 on delivery platforms) --
    # own-site-over-delivery-markup convention. "Umami" is a common
    # generic name; a same-named Long Island restaurant found is
    # unrelated and outside Manhattan. Confirmed single location.
    "UMAMI SUSHI": 495,
    # UES Japanese restaurant (1154 1st Avenue); Miso Soup, confirmed
    # via the restaurant's own menu. Confirmed single location.
    "UME": 550,
    # Hell's Kitchen steakhouse (440 9th Avenue); French Onion Soup,
    # confirmed via the restaurant's own menu. A real chain with a
    # second location in Bayside, Queens (outside Manhattan) --
    # Manhattan-only-scope convention, same logic as Tornado Crepes.
    "UNCLE JACK'S STEAKHOUSE": 1600,
    # Chinatown restaurant (73 Mulberry Street); HK-style Char Siu Lo
    # Mein, confirmed via the restaurant's own menu. Confirmed single
    # location.
    "UNCLE LOU": 850,
    # Financial District pizzeria (70 Vanderbilt Avenue); a
    # Neapolitan/Sicilian cheese slice, confirmed via the restaurant's
    # own menu. Confirmed single location.
    "UNCLE PAULS PIZZA NY": 425,
    # Hell's Kitchen restaurant (790 9th Avenue); Hainanese Pork Chop,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "UNCLE RAY'S": 1680,
    # Lower East Side pizzeria (17 Clinton Street); a cheese slice,
    # confirmed via the restaurant's own menu. Confirmed single
    # location.
    "UNCLE SAM PIZZA": 500,
    # East Village Chinese restaurant (38 East 8th Street); pan-fried
    # pork dumplings (6), confirmed via the restaurant's own menu.
    # Confirmed single location.
    "UNCLE TED'S": 1100,
    # UWS pizzeria (1596 Amsterdam Avenue); a grandma slice, confirmed
    # via the restaurant's own menu. Confirmed single location.
    "UNCLE TONY'S PIZZA": 415,
    # FiDi pizzeria (2 William Street); a plain cheese slice, confirmed
    # via the restaurant's own menu. A differently-named "Underground
    # Pizza Company" found elsewhere is a separate, unrelated business.
    # Confirmed single location.
    "UNDERGROUND PIZZA": 450,
    # UWS Thai restaurant (35 West 64th Street); Pia Goong (fried
    # shrimp spring roll), confirmed via a direct fetch of the
    # restaurant's own menu. Confirmed single location.
    "UNGLO": 1700,
    # Inwood restaurant (586 West 207th Street, registered DOHMH name
    # for "Unique Fusion Restaurant" at the same address); steamed pork
    # dumplings, confirmed via the restaurant's own menu. Confirmed
    # single location.
    "UNIQUE RESTAURANT": 1000,
    # Tribeca deli (177 Hudson Street); one egg on a roll, confirmed
    # via the restaurant's own menu. Confirmed single location.
    "UNITED GROCERY & DELI": 400,
    # Tribeca upscale Chinese/sushi restaurant (319 Greenwich Street,
    # a 2024 opening per Tribeca Citizen -- some delivery-platform
    # listings still carry an older "Mogao Palace" slug for the same
    # address); Pork Dumplings, confirmed via multiple delivery
    # platforms under the current name. Confirmed single location.
    "UPON THE PALACE": 1600,
    # Midtown East restaurant (145 East 50th Street) -- "Bistango" is
    # the ground-floor Italian restaurant and "Upstairs" the same
    # building's rooftop lounge (Kimberly Hotel), one DOHMH
    # registration covering both concepts; Romano Salad, confirmed via
    # Bistango's own delivery-platform menu. Confirmed single location.
    "UPSTAIRS / BISTANGO": 1100,
    # UWS poke/sushi restaurant (506 Amsterdam Avenue); Veggie Sunset
    # bowl, confirmed via multiple delivery-platform menus. Confirmed
    # single location.
    "UPTOWN POKE": 1399,
    # Harlem wing restaurant (1461 Amsterdam Avenue); a 6-piece wings
    # order (a la carte), confirmed via multiple delivery-platform
    # menus. Confirmed single location.
    "UPTOWN WINGZ": 1099,
    # Seaport hotel restaurant (33 Peck Slip, inside the 33 Hotel);
    # Marinated Olives & Feta (dinner shareable), confirmed via the
    # restaurant's own menu. Confirmed single location.
    "URBAN COVE SOCIETY & KITCHEN": 1400,
    # Chelsea all-vegan restaurant (265 West 23rd Street); Garlic
    # Broccoli, confirmed via the restaurant's own menu. A sister
    # restaurant, Urban Vegan Roots, is in Queens -- Manhattan-only-
    # scope convention, same logic as Uncle Jack's Steakhouse.
    "URBAN VEGAN KITCHEN": 1500,
    # Midtown deli (200 West 57th Street); a Sicilian Margherita Pizza
    # slice, confirmed via multiple delivery-platform menus. Confirmed
    # single location.
    "USA BROOKLYN DELICATESSEN": 795,
    # Hell's Kitchen Korean-fusion brunch restaurant (683 9th Avenue,
    # at the corner of West 47th Street); Turkey Bacon Eggs Benedict,
    # confirmed via multiple review-site menus. "UT47 MANHATTAN" (358
    # West 47th Street, the same corner building's other-street
    # address) is a second DOHMH registration of this same restaurant
    # -- same owner (Mi Young Yu), same since-2018 story, identical
    # description on every source -- not a second location; priced
    # once here.
    "UT 47 KITCHEN & BAR": 2295,
    # UWS diner (267 Amsterdam Avenue, operating as "Utopia"); a
    # Grilled Cheese Sandwich, confirmed via a delivery-platform menu.
    # Confirmed single location.
    "UTOPIA DINER": 1170,
    # Inwood Latin American restaurant (238A Sherman Avenue); Caribbean
    # Chicken Wings, confirmed via multiple delivery-platform menus.
    # Confirmed single location.
    "UTOPIA KITCHEN & LOUNGE": 1200,
    # Midtown Indian restaurant (1185 Avenue of the Americas, operating
    # as "Utsav Indian Bar and Grill"); a vegetarian lunch box (to go),
    # confirmed via the restaurant's own posted lunch pricing.
    # Confirmed single location.
    "UTSAV FESTIVE INDIA RESTAURANT": 900,
    # East Village South Asian restaurant (130 1st Avenue); Chicken
    # Over Rice, confirmed via multiple delivery-platform menus.
    # Confirmed single location.
    "UTSHOB": 899,
    # Morningside Heights/Columbia pizzeria (1024 Amsterdam Avenue); a
    # Tossed Fresh Salad, confirmed via multiple delivery-platform
    # menus. Confirmed single location.
    "V & T PIZZERIA": 450,
    # Times Square pizzeria (166 West 46th Street); a cheese slice,
    # confirmed via Yelp's own menu listing. Confirmed single
    # location.
    "VAL PIZZA": 550,
    # Bryant Park fine-dining Italian restaurant (126 West 42nd
    # Street); Bucatini all'Amatriciana, confirmed via multiple review
    # sites. Confirmed single location.
    "VALBELLA AT THE PARK": 3500,
    # Midtown New American restaurant (45 West 45th Street);
    # Valerie's Classic (2 eggs, home fries, bacon, sausage, sourdough
    # toast), confirmed via the restaurant's own menu. Confirmed
    # single location.
    "VALERIE": 1800,
    # Hell's Kitchen beer bar (815 9th Avenue); a Grilled Hot Dog and
    # Hand-Cut Fries, confirmed via multiple menu-aggregator listings.
    # Confirmed single location.
    "VALHALLA": 800,
    # Hell's Kitchen elevated-Thai restaurant (641 10th Avenue);
    # Chicken Satay, confirmed via the restaurant's own Toast ordering
    # page. Confirmed single location.
    "VALLA TABLE": 1200,
    # Lower East Side Mexican/tiki restaurant (106 Norfolk Street);
    # Tacos de Pollo, confirmed via a delivery-platform menu.
    # Confirmed single location.
    "VALLARTA TROPICAL": 1600,
    # Chinatown cafe (243 Grand Street, cash-only); Shrimp Noodles,
    # confirmed via a direct menu-price listing. Confirmed single
    # location.
    "VAN CAFE": 425,
    # East Village Vietnamese restaurant (234 East 4th Street); Banh
    # Beo (steamed rice cakes), confirmed via the restaurant's own
    # menu. Confirmed single location.
    "VAN DA": 800,
    # Grand Central's Vanderbilt Market food hall (230 Park Avenue) --
    # this DOHMH registration is specifically for one named vendor
    # within the hall, Bello & Angelo Pizza, not the food hall itself;
    # a Margherita cheese slice, confirmed via the vendor's own menu.
    "VANDERBUILT MARKET  - BARS & EATERIES / BELLO ANGELO": 450,
    # Kips Bay all-you-can-eat Gujarati vegetarian restaurant (409 3rd
    # Avenue); the prix-fixe thali price, confirmed via the
    # restaurant's own current pricing (a 2022 figure found is stale).
    # Confirmed single location.
    "VATAN": 4500,
    # Midtown all-vegan restaurant (24 West 45th Street); Fries,
    # confirmed via multiple delivery-platform menus. Confirmed single
    # location.
    "VEGAN ON THE FLY": 599,
    # Washington Heights seafood restaurant (1053 Saint Nicholas
    # Avenue); Shrimps Sweet Chilli Sauce (5), confirmed via a
    # delivery-platform menu. Confirmed single location.
    "VEGANO FISH MARKET & RESTAURANT": 900,
    # UWS Western-themed bar (509 Amsterdam Avenue, same ownership as
    # the former Jacob's Pickles in this space); every food item is a
    # flat $5, confirmed via local press coverage of its opening.
    # Confirmed single location.
    "VELVET COWBOY": 500,
    # Chelsea espresso bar (130 West 25th Street); a straight espresso,
    # confirmed via local press coverage. Confirmed single location.
    "VELVETTE ESPRESSO BAR": 350,
    # Chelsea Mediterranean/French fine-dining restaurant (85 10th
    # Avenue) -- a distinct business from the unrelated "Verde on
    # Smith" in Brooklyn; Salmon Tartare, confirmed via its own
    # website. Confirmed single location.
    "VERDE": 2400,
    # Lower East Side Pan-Asian bar (110 Rivington Street); Verlaine
    # Summer Rolls, confirmed via multiple delivery-platform menus.
    # Confirmed single location.
    "VERLAINE": 700,
    # Midtown cafe (48 West 46th Street); a Beef Hamburger, confirmed
    # via a delivery-platform menu. Confirmed single location (no
    # second Manhattan address found despite the "Veronica's Cafes"
    # catering-site branding).
    "VERONICA'S CAFE": 700,
    # Hell's Kitchen queer bar (714 9th Avenue); Deviled Eggs,
    # confirmed via multiple review sites. Confirmed single location.
    "VERS": 800,
    # Garment District American restaurant (218 West 35th Street); Hot
    # Steel Cut Oat & Quinoa Cereal, confirmed via the restaurant's own
    # breakfast menu. Confirmed single location.
    "VERSA": 1000,
    # Chelsea Market Taiwanese noodle stand (75 9th Avenue / 409 West
    # 15th Street); Very Spicy Vegan Dan Dan, confirmed via the
    # restaurant's own menu. Confirmed single location (no second NYC
    # address found).
    "VERY FRESH NOODLES": 1525,
    # SoHo fine-dining restaurant inside The Dominick Hotel (246 Spring
    # Street); a tuna appetizer served over a fish-shaped potato
    # crisp, confirmed via multiple review sites. Confirmed single
    # location.
    "VESTRY": 1200,
    # Murray Hill thin-crust pizzeria (178 Lexington Avenue); a 9"
    # Plain pizza, confirmed via a delivery-platform menu. Confirmed
    # single location.
    "VEZZO": 1500,
    # Hell's Kitchen Chinese-American restaurant (860 10th Avenue);
    # Wonton Soup, confirmed via a delivery-platform menu. Confirmed
    # single location.
    "VFC KITCHEN CHINESE FOOD": 515,
    # East Village Italian restaurant (87 East 4th Street); Bruschette
    # Romana, confirmed via multiple delivery-platform menus. Confirmed
    # single location.
    "VIA DELLA PACE": 1000,
    # Hell's Kitchen Italian restaurant (344 West 52nd Street); a
    # Meatball appetizer, confirmed via Yelp's own menu listing.
    # Confirmed single location.
    "VIA TOSCANA": 1200,
    # UWS deli (2130 Broadway); a Grilled Cheese sandwich, confirmed
    # via the restaurant's own Toast ordering page. A separately
    # registered "Viand Coffee Shop" (673 Madison Avenue) uses the
    # same generic "Viand" diner name but no shared ownership was
    # found -- priced independently.
    "VIAND CAFE": 1325,
    # UES diner, officially "Viand Coffee Shop of 61st St" (673 Madison
    # Avenue); a plain Beefburger, confirmed via a delivery-platform
    # menu. See VIAND CAFE for the shared-name note.
    "VIAND COFFEE SHOP": 515,
    # A genuine walk-in-welcome cafe/bar inside the Victoria's Secret
    # 5th Avenue flagship store (640 5th Avenue, 2nd floor) -- same
    # public-access logic as MO Lounge; an XL Chocolate Chip Cookie,
    # confirmed via local press coverage of its menu.
    "VICTORIA'S SECRET CHAMPAGNE BAR": 800,
    # Hell's Kitchen Mexican restaurant (248 West 55th Street); Chips &
    # Salsa, confirmed via multiple delivery-platform menus. Confirmed
    # single location.
    "VIDA VERDE": 1000,
    # FiDi Vietnamese restaurant (99 Nassau Street, branded "Vietspot");
    # Summer Rolls, confirmed via multiple delivery-platform menus.
    # Confirmed single location.
    "VIET SPOT": 750,
    # UES Vietnamese restaurant (1700 2nd Avenue); a Shrimp Summer
    # Roll, confirmed via a delivery-platform menu. Confirmed single
    # location.
    "VIETNAAM": 1156,
    # The Marriott Marquis's revolving 48th-floor restaurant (1535
    # Broadway); The View Burger, confirmed via multiple sources. "VIEW
    # LOUNGE" at the identical address is this same revolving floor's
    # bar/lounge side, not a second location -- priced once here.
    "VIEW RESTAURANT": 3600,
    # Port Authority Bus Terminal food-court pizzeria (625 8th Avenue);
    # a Neapolitan cheese slice, confirmed via the chain's own ordering
    # site. A real national mall-food-court chain, but this is its only
    # active Manhattan location -- Manhattan-only-scope convention,
    # same logic as Uncle Jack's Steakhouse.
    "VILLA FRESH ITALIAN KITCHEN": 495,
    # Greenwich Village Italian restaurant (69 MacDougal Street);
    # Assorted Cold Antipasto, confirmed via multiple review sites.
    # Confirmed single location.
    "VILLA MOSCONI": 1000,
    # Harlem fried-chicken restaurant (1739 Amsterdam Avenue, branded
    # "Village Chicken & Burger"); 4 Chicken Wings with Fries,
    # confirmed via a delivery-platform menu. Confirmed single
    # location.
    "VILLAGE CHICKEN AND BURGER": 699,
    # Greek taverna (81 University Place); Tzatziki, confirmed via
    # multiple delivery-platform menus. Confirmed single location.
    "VILLAGE TAVERNA": 1295,
    # The Lotte New York Palace hotel's breakfast restaurant (455
    # Madison Avenue); Steel Cut Oatmeal, confirmed via the hotel's
    # own listing. A hotel restaurant, but genuinely open to the
    # public, not guests-only.
    "VILLARD": 1800,
    # Harlem Mediterranean/Spanish restaurant (2211 Frederick Douglass
    # Boulevard); Tuscan kale Caesar salad, confirmed via multiple
    # review sites. Confirmed single location.
    "VINATERIA": 1300,
    # Little Italy restaurant since 1904 (119 Mott Street); Stuffed
    # Mushrooms appetizer, confirmed via the restaurant's own site.
    # Confirmed single location.
    "VINCENT'S": 1300,
    # Chelsea Italian chophouse (31 West 17th Street); Half Dozen
    # Oysters, confirmed via multiple sources. Confirmed single
    # location.
    "VINILE ITALIAN CHOPHOUSE": 2100,
    # Hell's Kitchen gluten-free Italian kitchen (658 9th Avenue);
    # Gluten-Free Crispy Tender and Fries Combo, confirmed via a
    # delivery-platform menu. Confirmed single location.
    "Vinny's gluten free kitchen": 1395,
    # Murray Hill rooftop lounge (303 Lexington Avenue, 16th floor);
    # House Salad, a real food item alongside its cocktail-forward
    # menu, confirmed via the venue's own site. Confirmed single
    # location.
    "VINTAGE GREEN ROOFTOP": 1400,
    # Chelsea steakhouse (35 West 19th Street); Classic Caesar,
    # confirmed via multiple review sites. Confirmed single location.
    "VINYL STEAKHOUSE": 1800,
    # Times Square barbecue restaurant (152 West 44th Street); Candied
    # Bacon appetizer, confirmed via the restaurant's own site.
    # Confirmed single location.
    "VIRGIL'S BBQ": 1795,
    # East Village American restaurant (200 East 3rd Street); French
    # Fries, confirmed via a delivery-platform menu. Confirmed single
    # location.
    "VIRGINIA'S": 1200,
    # East Village Sicilian bakery/cafe (86 East 7th Street); Sicilian
    # Scramble breakfast item, confirmed via the restaurant's own
    # site. Confirmed single location.
    "VISIT SICILY NYC": 700,
    # Garment District pizzeria (464 9th Avenue); cheese slice,
    # confirmed via the restaurant's own site. Confirmed single
    # location.
    "VITO'S SLICES AND ICES": 420,
    # Hell's Kitchen Thai restaurant and bar, branded "V{IV}" (717 9th
    # Avenue); Chicken Satay, confirmed via multiple sources.
    # Confirmed single location.
    "VIV THAI RESTAURANT": 1700,
    # Lower East Side birria-taco counter (153 Ludlow Street); a Red
    # Taco with consome, confirmed via the restaurant's own site.
    # Confirmed single location.
    "VIVA BIRRIA": 500,
    # Upper East Side crepe cafe (958 Lexington Avenue); Sugar & Lemon
    # Crepe, confirmed via a delivery-platform menu under the
    # differently-spelled name "Vive La Crepe" at the identical
    # address -- same business, a DOHMH/public-facing spelling
    # mismatch rather than a different one.
    "VIVA LA CREPES & CAFÉ": 1121,
    # Flatiron acai/poke bowl spot (303 Park Avenue South); Yuzu Fresh
    # Shrimp Bowl, confirmed via a delivery-platform menu. Confirmed
    # single location.
    "VIVIBOWL": 1480,
    # Greenwich Village Belgian beer bar (148 West 4th Street);
    # Belgian pommes frites, a real food item alongside its
    # beer-forward menu, confirmed via the bar's own site. Confirmed
    # single location.
    "VOL DE NUIT": 1000,
    # Financial District coffee shop (110 William Street); drip
    # coffee, confirmed via the cafe's own site. Confirmed single
    # location.
    "VOYAGER ESPRESSO": 250,
    # Greenwich Village noodle house (144 West 4th Street); Egg Roll
    # (Pork), confirmed via the restaurant's own site. Confirmed
    # single location.
    "W4 NOODLE HOUSE": 375,
    # Upper East Side Sichuan restaurant, branded "Wa Jeal Sichuan
    # Chili House" (1588 2nd Avenue); Dan Dan Noodles with
    # Chili-minced Pork, confirmed via multiple sources. Confirmed
    # single location.
    "WA JEAL": 895,
    # Lower East Side Chinese restaurant (557 Grand Street); a
    # weekday lunch special (Chicken w/ Broccoli), confirmed via the
    # restaurant's own site. Confirmed single location.
    "WA LUNG KITCHEN": 600,
    # Lower East Side hand-roll sushi bar (115 Essex Street); Nori
    # Edamame, confirmed via multiple sources. Confirmed single
    # location.
    "WABI NORI": 750,
    # East Village waffle-bowl/acai cafe (229 East 14th Street);
    # Avocado Toast, confirmed via a delivery-platform menu. Confirmed
    # single location.
    "WAFFEE": 899,
    # Washington Heights diner (3915 Broadway); Pancakes, confirmed
    # via a delivery-platform menu. Confirmed single location.
    "WAHI DINER": 975,
    # Upper East Side American tavern (1278 3rd Avenue); Little Gem
    # Caesar, confirmed via the restaurant's own site. Confirmed
    # single location.
    "WAINWRIGHT'S TAVERN": 1800,
    # Tribeca tavern + pub (16 North Moore Street); 8 oz Sirloin
    # Burger lunch special, confirmed via multiple sources. Confirmed
    # single location.
    "WALKER'S": 1175,
    # Financial District kosher steakhouse, branded "Wall Street Grill
    # by Bordeaux" (128 Pearl Street); Fire Dragon Roll, its cheapest
    # confirmed item, via the restaurant's own site. Confirmed single
    # location.
    "WALL STREET GRILL": 2400,
    # Chelsea Thai restaurant, branded "Wan Waan" (200 8th Avenue);
    # Crab Rangoon, confirmed via the restaurant's own site. Confirmed
    # single location.
    "WAN WAAN": 1400,
    # Flatiron Thai restaurant, branded "Wanglang" (49 West 24th
    # Street); Som Tum Thai (papaya salad), confirmed via multiple
    # sources. Confirmed single location.
    "WANGLANG": 1600,
    # Midtown East DOHMH registration shared by two distinct
    # restaurants at 245 East 44th Street -- the casual "Wano"
    # izakaya and the Michelin-starred "sushi AMANE" omakase counter
    # (confirmed two separate active businesses, not a chain).
    # Priced as the more accessible Wano side: Cucumber Salad,
    # confirmed via a delivery-platform menu.
    "WANO/ SUSHI AMANE": 1000,
    # Greenwich Village bubble-tea shop (37 East 8th Street); Luye
    # Biluochun Green Tea, its cheapest item, confirmed via a
    # delivery-platform menu. A tea shop, same drink-as-food
    # convention as a coffee shop.
    "WANPO TEA SHOP": 575,
    # Financial District grab-and-go pasta counter inside the Oculus
    # (185 Greenwich Street); a half-size pasta, confirmed via the
    # restaurant's own site. Confirmed single location.
    "WANT ITALY PASTA & GO": 999,
    # Tribeca restaurant inside the Warren Street Hotel (86 Warren
    # Street); Caesar Salad, its cheapest confirmed item, via
    # multiple sources. Confirmed single location.
    "WARREN STREET BAR & RESTAURANT": 2400,
    # Tribeca cocktail bar with a Mediterranean-ish food menu (77
    # Warren Street); Fried Oysters, confirmed via multiple sources.
    # Confirmed single location.
    "WARRENPEACE": 1800,
    # Financial District fast-casual sushi/bento counter (185
    # Greenwich Street); Spicy Tuna, confirmed via the restaurant's
    # own site. Confirmed single location.
    "WASABI SUSHI & BENTO": 1205,
    # West Village diner (150 West 4th Street); Plain Beef Burger,
    # confirmed via a delivery-platform menu. Confirmed single
    # location.
    "WASHINGTON SQUARE DINER": 1295,
    # South Street Seaport waterfront bar (78 South Street, Pier 15);
    # French Fries, a real food item alongside its bar-forward menu,
    # confirmed via the bar's own site. Confirmed single location.
    "WATERMARK BAR": 500,
    # Hamilton Heights juice bar (1705 Amsterdam Avenue); a muffin,
    # its cheapest food item, confirmed via a delivery-platform menu.
    # Confirmed single location.
    "WATERMELON WORLD JUICES": 300,
    # Harlem Jamaican restaurant (641 Malcolm X Boulevard); Jerk
    # Chicken Meal, confirmed via a delivery-platform menu. "WAT'S ON
    # YOUR PLATE" (no "2") at 513 West 145th Street is this same
    # brand's other Manhattan registration, now confirmed closed --
    # priced only the surviving location.
    "WAT'S ON YOUR PLATE 2": 800,
    # Greenwich Village diner (385 6th Avenue); Grilled Cheese,
    # confirmed via a delivery-platform menu. Confirmed single
    # location.
    "WAVERLY DINER": 995,
    # SoHo Indonesian restaurant (20 Spring Street); Avocado Gado
    # Toast, its cheapest confirmed item, via multiple sources.
    # Confirmed single location, Michelin-recognized.
    "WAYAN": 2000,
    # Chelsea fast-food burger chain location (295 7th Avenue); Craft
    # Your Own Single burger. A real small national chain, but this
    # is its only active Manhattan location -- Manhattan-only-scope
    # convention, same logic as Wayback Burgers' peers (Mastro's
    # Steakhouse, Toastique).
    "WAYBACK BURGERS": 779,
    # Lower East Side Thai counter (100 Forsyth Street); Peek Gai Tod
    # (fried chicken wings) at the Little Wayla counter, confirmed via
    # the restaurant's own site. Also has a Dumbo/Brooklyn (Time Out
    # Market) location -- only one active Manhattan location,
    # Manhattan-only-scope convention. Confirmed open.
    "WAYLA / LITTLE WAYLA": 1600,
    # Kips Bay noodle shop (134 East 27th Street); Scallion Pancake,
    # confirmed via a delivery-platform menu. Confirmed single
    # location, confirmed open.
    "WE NOODLE": 799,
    # Tribeca cocktail bar (159 Duane Street); happy-hour oysters at
    # $1 each, confirmed via the bar's own site. Has a Prospect
    # Heights, Brooklyn sibling, but only one active Manhattan
    # location. Confirmed open.
    "WEATHER UP": 100,
    # Theater District cafe (407 West 42nd Street); WBC's Famous
    # Risotto Balls, confirmed via a delivery-platform menu. Confirmed
    # single location, confirmed open.
    "West Bank Cafe": 1400,
    # Chinatown Malaysian restaurant (69 Bayard Street); Roti Canai,
    # confirmed via extensive review coverage. Confirmed single
    # location, confirmed open.
    "WEST NEW MALAYSIA RESTAURANT": 695,
    # Morningside Heights restaurant (1288 Amsterdam Avenue); lunch
    # special, confirmed via a delivery-platform menu. Confirmed
    # single location, confirmed open.
    "WEST PLACE": 1000,
    # Chinatown rice-roll counter (124 Hester Street); Plain Rice
    # Roll, confirmed via a delivery-platform menu. Confirmed single
    # location, confirmed open.
    "WEST RICE ROLL KING": 450,
    # West Village 24-hour deli (84 7th Avenue South); Arizona
    # Wrap/panini, confirmed via a delivery-platform menu. Confirmed
    # single location, confirmed open.
    "WEST VILLAGE FINEST": 1095,
    # West Village restaurant (242 West 10th Street); Hamachi crudo,
    # its cheapest confirmed item, via a delivery-platform menu.
    # Confirmed single location, confirmed open.
    "WEST10WEST": 2500,
    # Upper West Side restaurant (174 West 72nd Street); Standard
    # Fries, confirmed via a delivery-platform menu. Confirmed single
    # location, confirmed open.
    "WESTLAND ROE": 900,
    # Upper West Side diner (2020 Broadway); Matzoh Ball Soup,
    # confirmed via a delivery-platform menu. Confirmed single
    # location, confirmed open.
    "WESTSIDE RESTAURANT": 650,
    # Chelsea tavern (360 West 23rd Street); Hummus with Pita,
    # confirmed via a delivery-platform menu. Confirmed single
    # location, confirmed open.
    "WESTSIDE TAVERN": 1200,
    # Upper West Side sushi spot (691 Amsterdam Avenue); Vegetable Egg
    # Roll, confirmed via a delivery-platform menu. Confirmed single
    # location, confirmed open.
    "WESTSIDE WOK / KONATA SUSHI BAR": 400,
    # Greenwich Village falafel counter (124 MacDougal Street);
    # Hummus, confirmed via a delivery-platform menu. Confirmed single
    # location, confirmed open.
    "WHAT THE FALAFEL": 690,
    # Chinatown/Little Italy tavern (79 Baxter Street); Bowl O'
    # Pickles, confirmed via the bar's own menu. Confirmed single
    # location, confirmed open.
    "WHISKEY TAVERN": 600,
    # East Village bar (29 East 3rd Street); Ferris Deluxe Mixed Nuts
    # from the "Snack Attack" menu, confirmed via the bar's own site.
    # Confirmed single location, confirmed open.
    "WHISKEY TOWN": 300,
    # Chelsea Venezuelan restaurant (228 West 18th Street); Tequenos,
    # confirmed via a delivery-platform menu. Confirmed single
    # location, confirmed open.
    "WHITE MAIZE": 1200,
    # Greenwich Village tavern (21 Waverly Place); Caesar Salad,
    # confirmed via a delivery-platform menu. Confirmed single
    # location (owner's other restaurants are differently named, not
    # additional White Oak Tavern locations). Confirmed open.
    "WHITE OAK TAVERN": 1500,
    # Midtown whoopie-pie shop (42 West 42nd Street); Milk Chocolate
    # Favourite whoopie pie, confirmed via the shop's own site. "WHOOPS!"
    # shares this exact address with no independent business found
    # under that name -- treated as a duplicate DOHMH registration of
    # this same shop, not priced separately. Confirmed single
    # location, confirmed open.
    "WHOOPIE COMPANY": 1100,
    # Greenwich Village bar (149 Bleecker Street); Fried Mozzarella,
    # confirmed via a delivery-platform menu. Confirmed single
    # location, confirmed open.
    "WICKED WILLY'S": 800,
    # West Village restaurant (535 Hudson Street); Avocado Toast,
    # confirmed via a delivery-platform menu. Small 3-location
    # mini-chain (West Village, Williamsburg, Park Slope), but only
    # one active Manhattan location -- Manhattan-only-scope
    # convention. Confirmed open.
    "WILD": 1200,
    # Soho vegan restaurant (380 Broome Street); Spring Rolls,
    # confirmed via a delivery-platform menu. Now trades as "LuAnne's
    # Wild Ginger All-Asian Vegan" at the same address -- same
    # business under a newer trade name, priced under the DOHMH-
    # registered name. Confirmed single location, confirmed open.
    "WILD GINGER VEGETARIAN KITCHEN": 690,
    # Chelsea restaurant (505 West 23rd Street); Sweet Potato Tater
    # Tots, confirmed via a delivery-platform menu. Confirmed single
    # location, confirmed open.
    "WILDFLOWER": 1300,
    # East Village bakery (23 2nd Avenue); Millet Mochi Donut,
    # confirmed via a delivery-platform menu. Original Win Son is in
    # Williamsburg, Brooklyn, but this is the only active Manhattan
    # location -- Manhattan-only-scope convention. Confirmed open.
    "WIN SON BAKERY": 500,
    # Hell's Kitchen wine bar (405 West 44th Street); Hummus,
    # confirmed via a delivery-platform menu. Confirmed single
    # location, confirmed open.
    "WINE ESCAPE": 900,
    # NoMad wine bar (41 East 30th Street); Pan Fried Cigars,
    # confirmed via a delivery-platform menu. Confirmed single
    # location, confirmed open.
    "WINE:30": 1000,
    # East Harlem restaurant (2109 1st Avenue); Beef or Shrimp Chow
    # Mein, confirmed via a delivery-platform menu. Now shows storefront
    # signage as "Wing Gong I Kitchen"/"New Wing Gong" at the same
    # address -- same business, minor name drift, priced under the
    # DOHMH-registered name. Confirmed single location, confirmed open.
    "WING GONG RESTAURANT": 425,
    # East Harlem restaurant (159 East 116th Street); BBQ Burger
    # Sandwich, confirmed via a delivery-platform menu. Now operates
    # as "American Wing Company"/"American Wing - Wing Plus" at the
    # same address -- same business, minor name drift, priced under
    # the DOHMH-registered name. Confirmed single location, confirmed
    # open.
    "WING PLUS": 799,
    # East Harlem restaurant (2308 1st Avenue); Roast Pork Egg Roll,
    # confirmed via a delivery-platform menu. Confirmed single
    # location, confirmed open.
    "WING WAH": 235,
    # Hamilton Heights restaurant (1624 Amsterdam Avenue); Chicken
    # Scraps, a regular-menu item (not the kids' menu), confirmed via
    # a delivery-platform menu. Confirmed single location, confirmed
    # open.
    "WINNIE SAID": 1200,
    # Midtown jazz club/bar inside the Refinery Hotel (63 West 38th
    # Street); Ramen Spiced Shishitos, confirmed via the venue's own
    # menu -- genuinely no cover charge/drink minimum, open to
    # walk-ins. Confirmed single location, confirmed open.
    "WINNIE'S JAZZ BAR": 1400,
    # Garment District Korean tteokbokki shop (330 7th Avenue);
    # Topokki, confirmed via a delivery-platform menu. Confirmed
    # single location, confirmed open.
    "WITCH TOPOKKI": 1295,
    # Chinatown diner (15 Mott Street); Fried Rice with Vegetable &
    # Egg, confirmed via a delivery-platform menu. A separate
    # storefront/business from the famous "Wo Hop" at 17 Mott Street,
    # not a duplicate. Confirmed single location, confirmed open.
    "WO HOP NEXT DOOR": 1295,
    # Upper East Side Chinese restaurant (1570 3rd Avenue); Egg Roll,
    # confirmed via a delivery-platform menu. "Wok 88"/"Hot Wok 88" is
    # used by unrelated restaurants in other states, but only one
    # active Manhattan location found. Confirmed open.
    "WOK 88": 225,
    # Tribeca restaurant (181 Duane Street); "Duane Sampler" (three
    # appetizers), confirmed via the restaurant's own site. Confirmed
    # single location, confirmed open.
    "WOK IN DUANE": 1900,
    # Chinatown Malaysian/Southeast Asian restaurant (11 Mott Street);
    # Roti Canai, confirmed via current review/menu sourcing. Confirmed
    # single location, confirmed open.
    "WOK WOK RESTAURANT": 549,
    # Midtown East kosher steakhouse (16 East 48th Street); 100%
    # Natural Grass-Fed Beef Burger, confirmed via the restaurant's own
    # menu. A Brooklyn sibling closed during Covid -- only one active
    # location remains. Confirmed open.
    "WOLF & LAMB STEAKHOUSE": 1600,
    # Financial District cafe (213 Pearl Street); 4 Spring Rolls,
    # confirmed via a delivery-platform menu. Shares its exact address
    # with "Yao Modern Cantonese Cuisine" below, but confirmed to be a
    # genuinely different business (a lower-floor cafe vs. a 2nd-floor
    # fine-dining restaurant), not a duplicate registration. Confirmed
    # single location, confirmed open.
    "WOLF FOREST": 725,
    # Upper East Side Vietnamese restaurant (1716 1st Avenue); Coconut
    # Cake, confirmed via current menu sourcing. Confirmed single
    # location, confirmed open.
    "WONDER PHO": 720,
    # East Village cocktail bar (96 2nd Avenue); Hi There Cold Noodles,
    # a real food item alongside its drinks menu, confirmed via the
    # bar's own site. Confirmed single location, confirmed open.
    "WONDERLAND BAR": 1100,
    # Chinatown soy/tofu shop (230 Grand Street); a small bag of tofu
    # puffs, confirmed via current menu sourcing. Confirmed single
    # location, confirmed open.
    "WONG SUN HING LUNG": 300,
    # Chinatown noodle shop (56 Mott Street); Pan Fried Bun, confirmed
    # via a delivery-platform menu. Confirmed single location,
    # confirmed open.
    "WONTON NOODLE 1978": 875,
    # Chelsea/Garment District Korean fusion bar (371 7th Avenue);
    # Fried Spam, confirmed via a delivery-platform menu. Confirmed
    # single location, confirmed open.
    "WOOGA": 1200,
    # Koreatown grab-and-go cafeteria (12 West 32nd Street); Kimchi
    # Fried Rice with Fried Egg, confirmed via current menu sourcing.
    # Confirmed single location, confirmed open.
    "WOORIJIP": 500,
    # Upper East Side deli/grill (1125 Lexington Avenue); a muffin,
    # confirmed via a delivery-platform menu. Confirmed single
    # location, confirmed open.
    "WRAP N RUN GRILL": 375,
    # Morningside Heights Chinese-and-bagels cafe (2897 Broadway); Egg
    # + Cheese Sandwich, confirmed via a delivery-platform menu.
    # Commonly also styled "Nussbaum & Wu," the same business.
    # Confirmed single location, confirmed open.
    "WU & NUSSBAUM": 700,
    # Midtown West Sichuan restaurant (36 West 48th Street); Szechuan
    # Pork Dumpling with Roasted Chili Vinaigrette, confirmed via
    # current menu sourcing. Confirmed single location, confirmed
    # open.
    "WU LIANG YE": 795,
    # Midtown East pizzeria (163 East 52nd Street); cheese slice,
    # confirmed via current menu sourcing. Confirmed single location,
    # confirmed open.
    "XENO'S PIZZA": 425,
    # East Harlem Chinese restaurant (2331 1st Avenue); Egg Roll,
    # confirmed via a delivery-platform menu. A 15+ year neighborhood
    # spot. Confirmed single location, confirmed open.
    "XIANG DRAGON": 100,
    # Hell's Kitchen crab house (650 9th Avenue, business formally
    # "Xie Bao"); Crab Roe Willow Leaf Bun, confirmed via a
    # delivery-platform menu. Chain has locations in Flushing and
    # Edison, NJ, but this is its only active Manhattan location --
    # Manhattan-only-scope convention. Confirmed open.
    "XIEBAO CRAB HOUSE": 375,
    # East Harlem Chinese restaurant (305 East 115th Street); Egg Roll,
    # confirmed via current menu sourcing. Confirmed single location,
    # confirmed open.
    "XING DRAGON": 300,
    # Chinatown Cantonese BBQ/roast-meats shop (89 East Broadway);
    # Roast Pork on Rice, confirmed via current menu sourcing.
    # Confirmed single location, confirmed open.
    "XING WONG BBQ": 475,
    # Chinatown Chinese/cafe-grill (41 Elizabeth Street); Steamed
    # Shrimp and Pork Dumpling, confirmed via a delivery-platform menu.
    # Confirmed single location, confirmed open.
    "XO TASTE": 695,
    # East Village Japanese restaurant, 2nd floor (225 East 14th
    # Street); Spicy Tuna Roll, confirmed via current menu sourcing.
    # Confirmed single location, confirmed open.
    "YAKI SUSHI": 1295,
    # Chelsea Japanese BBQ restaurant (37 West 17th Street); Edamame,
    # its cheapest confirmed item on a high-end menu, via current menu
    # sourcing. Confirmed single location, confirmed open.
    "YAKINIKU FUTAGO": 900,
    # Midtown yakitori counter (118 Madison Avenue, business formally
    # "Nonono"); a chicken skewer (Thigh Yakitori), confirmed via a
    # delivery-platform menu. Confirmed single location, confirmed
    # open.
    "YAKITORI NO NO NO": 300,
    # Midtown West yakitori restaurant (251 West 55th Street); Mizore
    # Gake (deep-fried eggplant & mochi), confirmed via current menu
    # sourcing. Confirmed single location, confirmed open.
    "YAKITORI TOTTO": 900,
    # Midtown West restaurant (60 West 48th Street, business formally
    # "Yama Ramen and Sushi Bar"); California Roll, confirmed via a
    # delivery-platform menu. Confirmed single location, confirmed
    # open.
    "YAMA RAMEN": 800,
    # Chinatown stall (98 Mott Street); Frozen Hot Bean Curd (tofu
    # pudding/douhua), confirmed via current NYC delivery listing.
    # First US outpost of a Hong Kong chain, but only one NYC location.
    # Confirmed open.
    "YAN WO DOU BUN": 375,
    # Washington Heights restaurant (816 West 187th Street, business
    # formally "Yang Garden"); Crab Rangoon Triangle (6pc), confirmed
    # via current menu sourcing. Confirmed single location, confirmed
    # open.
    "YANG 816 GARDEN CHINESE RESTAURANT": 750,
    # Chelsea coffee shop (96 7th Avenue); Espresso, confirmed via
    # current menu sourcing. Confirmed single location, confirmed
    # open.
    "YANNI'S COFFEE": 300,
    # Midtown East Lebanese restaurant (319 East 53rd Street); Labneh,
    # its cheapest confirmed mezze item, via current menu sourcing.
    # Confirmed single location, confirmed open.
    "YARA": 1400,
    # Lower East Side speakeasy-style tapas bar (119 Orchard Street);
    # White Rice, confirmed via a menu aggregator. Confirmed single
    # location, confirmed open.
    "YE'S APOTHECARY": 200,
    # Midtown West Greek restaurant (209 West 57th Street); Baklava,
    # confirmed via its Toast online-ordering menu. Confirmed single
    # location, confirmed open.
    "YEERO GREEK EATERY": 750,
    # Financial District bao shop (38 Rector Street); Garlic Cucumber,
    # confirmed via a delivery-platform menu. Confirmed single
    # location, confirmed open.
    "YEH'S BAO": 799,
    # Gramercy Mexican spot (102 3rd Avenue); Bean & Cheese Taco,
    # confirmed via a delivery-platform/Yelp menu. Confirmed single
    # location, confirmed open.
    "YELLOW ROSE": 1000,
    # Midtown East Thai/Japanese izakaya (301 East 49th Street);
    # Spring Roll (VG), confirmed via its Toast menu. Confirmed single
    # location, confirmed open.
    "YEZO THAI ISANKAYA": 1295,
    # Chinatown noodle stall (88 Elizabeth Street); plain Steamed Rice
    # Roll, confirmed via a menu aggregator. Confirmed single
    # location, confirmed open.
    "YI JI SHI MO NOODLE": 200,
    # Upper East Side Greek cafe (404 East 69th Street, co-located
    # with the separately-run York Coffee and Creperie kiosk at the
    # same address, not a duplicate); Spanakopita, confirmed via
    # Order.online/MenuPages. Confirmed single location, confirmed
    # open.
    "YIA YIA": 775,
    # FiDi food court (18 Beaver Street); House Special Mixed
    # Vegetable on White Rice, confirmed via Yelp/allmenus. Confirmed
    # single location, confirmed open.
    "YIP'S FOOD COURT": 475,
    # Chinatown bakery/noodle stall (150 Mott Street, current signage
    # reads "Yiwanmen," a close-enough match to the DOHMH-registered
    # "Chong Qing Noodle" label at this same address); Pork Belly Bao,
    # confirmed via a menu aggregator. Confirmed single location,
    # confirmed open.
    "YIWANMEN / CHONG QING NOODLE": 625,
    # East Village sushi spot (84 East 2nd Street, unrelated to the
    # defunct UK "YO! Sushi" chain); Yellowtail nigiri, confirmed via
    # a delivery-platform menu. Confirmed single location, confirmed
    # open.
    "YO SUSHI": 350,
    # Upper East Side Chinese restaurant (1407 Madison Avenue);
    # Vegetable Noodle Soup, confirmed via a DoorDash menu. Confirmed
    # single location, confirmed open.
    "YOAN MING GARDEN": 475,
    # East Village ramen bar (573 2nd Avenue); Pork Yaki-Gyoza (6pc),
    # confirmed via UberEats/Yelp. Confirmed single location,
    # confirmed open.
    "YOI RAMEN & TEA": 700,
    # East Village omakase counter (41 Avenue B); Spicy Scallop Roll
    # (a la carte), confirmed via Postmates/UberEats. Reservation-only
    # via Resy but not a private club. Confirmed single location,
    # confirmed open.
    "YOKOX OMAKASE": 800,
    # Lower East Side restaurant (90 Clinton Street); Crunchy Pickled
    # Cucumber starter, confirmed via its Toast menu. Confirmed single
    # location, confirmed open.
    "YONGCHUAN": 1400,
    # Koreatown-area Korean BBQ (8 West 36th Street); an extra banchan
    # side order, confirmed via a menu aggregator/PriceListo. Confirmed
    # single location, confirmed open.
    "YOON HAEUNDAE GALBI": 300,
    # Upper East Side pizzeria (434 East 72nd Street); regular cheese
    # slice, confirmed via Slice/Yelp. Confirmed single location,
    # confirmed open.
    "YORK AVE PIZZA": 350,
    # Upper East Side cafe (404 East 69th Street, co-located with the
    # separately-run Yia Yia at the same address, not a duplicate);
    # butter croissant, confirmed via its Toast menu. Confirmed single
    # location, confirmed open.
    "YORK COFFEE AND CREPERIE": 400,
    # Soho Korean spot (46 Grand Street); Beef Bulgogi Yubu (a la
    # carte), confirmed via DoorDash/UberEats. Confirmed single
    # location, confirmed open.
    "YUBU SOHO": 400,
    # Midtown West food-court stall (42 West 38th Street); Chicken
    # with Scallions, confirmed via a delivery-platform menu. Confirmed
    # single location, confirmed open.
    "YUE DIAN XUAN": 1400,
    # Two-table Chinatown bakery (137 East Broadway); baked pork bun,
    # confirmed via a menu aggregator. Confirmed single location,
    # confirmed open.
    "YUE LAI BAKERY": 150,
    # East Village Japanese restaurant (1557 2nd Avenue); Oshitashi
    # (boiled spinach appetizer), confirmed via MenuPages/Tripadvisor.
    # Confirmed single location, confirmed open.
    "YUKA": 395,
    # Upper West Side sushi restaurant (165 West 72nd Street, operates
    # on-site as "Sushi Yuki"); avocado roll, confirmed via a menu
    # aggregator. Confirmed single location, confirmed open.
    "YUKI JAPANESE RESTAURANT": 600,
    # Lower East Side sushi counter (37 Allen Street, now combined
    # on-site with "O Ramen & Dim Sum"); taro buns, confirmed via a
    # menu aggregator. Confirmed single location, confirmed open.
    "YUKI SUSHI": 495,
    # Vanderbilt Market stall, Midtown (230 Park Avenue); Set of 2
    # Combo Yubu, confirmed via Yelp/UberEats. Confirmed single
    # location, confirmed open.
    "YUM YUBU": 1099,
    # Hell's Kitchen Vietnamese restaurant (662 9th Avenue); Original
    # Spring Rolls, confirmed via a menu aggregator. Confirmed single
    # location, confirmed open.
    "YUM YUM TOO": 700,
    # Hell's Kitchen Italian spot (695 9th Avenue); Fettuccine Alfredo,
    # confirmed via UberEats/DoorDash. Confirmed single location,
    # confirmed open.
    "YUMMY CHEESE PASTA": 990,
    # Upper East Side Chinese restaurant (1557 Lexington Avenue);
    # Mixed Chinese Vegetable (lunch), confirmed via a menu aggregator.
    # Confirmed single location, confirmed open.
    "YUMMY CITY": 500,
    # Chelsea sushi-burrito spot (267 West 17th Street, also
    # on-site-branded "Maru 2"); seaweed salad, confirmed via
    # Yelp/checkle. Confirmed single location, confirmed open.
    "YUMMY STICK": 400,
    # Chinatown seafood restaurant (47 East Broadway); taro cake,
    # confirmed via a TikTok food-review post citing menu prices,
    # cross-checked against a Tripadvisor listing -- a weaker source
    # than a direct menu, kept because corroborated. Confirmed single
    # location, confirmed open.
    "YUNG SUN SEAFOOD RESTAURANT": 70,
    # Upper East Side cafe (1350 Madison Avenue); a mini sandwich
    # (roast chicken/flounder/tuna), confirmed via Tripadvisor/allmenus.
    # Confirmed single location, confirmed open.
    "YURA": 525,
    # Tribeca French bistro (385 Greenwich Street); pomme frites,
    # confirmed via the restaurant's own site. Confirmed single
    # location, confirmed open.
    "YVES": 1000,
    # Chelsea pizzeria (803 8th Avenue, operates on-site as "Z Grill
    # Pizzeria"); Greek salad, confirmed via Slice/Yelp. Confirmed
    # single location, confirmed open.
    "Z-GRILL SALAD PIZZA": 1095,
    # Upper West Side Middle Eastern restaurant (963 Amsterdam
    # Avenue); baba ghanoush, confirmed via ezCater/Slice. Confirmed
    # single location, confirmed open.
    "ZAAD": 500,
    # Lower East Side luncheonette (500 Grand Street); hamburger,
    # confirmed via a menu aggregator. Confirmed single location,
    # confirmed open.
    "ZAFI'S LUNCHEONETTE": 425,
    # Hell's Kitchen Mediterranean spot (580 9th Avenue); lamb gyro
    # wrap, confirmed via DoorDash/the restaurant's own site. Confirmed
    # single location, confirmed open.
    "ZARA EXPRESS": 1275,
    # Chinatown/Lower East Side pizzeria (84 Hester Street); cheese
    # slice, confirmed via Slice/the restaurant's own site. Confirmed
    # single location, confirmed open.
    "ZARA PIZZA": 300,
    # Midtown East Turkish grill (862 2nd Avenue); hummus appetizer,
    # confirmed via DoorDash/UberEats/Postmates. Part of a ~5-location
    # regional "Zara" group, but this is the only active Manhattan
    # location (the others are Staten Island/Queens) -- eligible per
    # Manhattan-only-scope convention. Confirmed open.
    "ZARA TERRACE": 1100,
    # Tribeca/FiDi border American spot (104 Greenwich Street); plain
    # toast, confirmed via DoorDash/Toast. Confirmed single location
    # (an unconfirmed second Midtown spot is still unopened), confirmed
    # open.
    "ZAZA GREENWICH ST": 356,
    # Upper West Side cafe (2661 Broadway); Bavarian croissant,
    # confirmed via UberEats/Postmates. Confirmed single location,
    # confirmed open.
    "ZELMA'S CAFFE": 475,
    # Garment District ramen/sushi spot (150 West 36th Street); weekday
    # cash lunch special roll, confirmed via the restaurant's own site.
    # Confirmed single location since 2013, confirmed open.
    "ZEN RAMEN & SUSHI": 1099,
    # Lower East Side omakase counter (235 Eldridge Street); akami
    # (lean tuna) a la carte nigiri, confirmed via a menu
    # aggregator/Tripadvisor. Confirmed single location, confirmed
    # open.
    "ZEN SUSHI OMAKASE": 800,
    # Garment District Italian bakery (499 7th Avenue, DOHMH-listed as
    # "Fashion Avenue"); ham and cheese pizza slice, confirmed via
    # DoorDash/PriceListo. Brand has Las Vegas/Dallas locations but
    # only this one Manhattan location, per its own locations page.
    # Confirmed open.
    "ZEPPOLA ITALIAN BAKERY": 695,
    # Lower East Side Moroccan spot in Essex Market (88 Essex Street);
    # hummus with pita, confirmed via DoorDash. Confirmed single
    # location, confirmed open.
    "ZERZA": 875,
    # Chinatown/Nolita cafe (98 Mott Street); sesame ball, confirmed
    # via DoorDash. Confirmed single location, confirmed open.
    "ZHEN PIN CAFE": 175,
    # Murray Hill Korean spot (542 3rd Avenue); fried dumplings,
    # confirmed via DoorDash/UberEats. Brand ("Ziggle Tofu & Grill")
    # has Long Island City/Flushing locations but only this one
    # Manhattan location. Confirmed open.
    "ZIGGLE K-FOOD": 1095,
    # Chinatown spot (147 Mott Street); braised quail eggs, confirmed
    # via UberEats. "Ziyan Baiwei Chicken" is an international chain
    # with a Flushing location but only this one Manhattan location.
    # Confirmed open.
    "ZIYAN CHICKEN": 900,
    # Upper West Side grab-and-go Ethiopian spot (973 Columbus Avenue);
    # injera, confirmed via the business's own site. A prior "Zoma"
    # Harlem restaurant (different address) closed during the pandemic
    # and isn't currently operating, so this 2025 standalone concept
    # has no active sibling location. Confirmed open.
    "ZOMA EXPRESS": 200,
    # Tribeca mezcaleria (353 Greenwich Street); nachos, confirmed via
    # Allmenus/DoorDash. Confirmed single location, confirmed open.
    "ZONA TRIBECA MEZCALERIA": 1300,
    # Hell's Kitchen Thai spot (460 9th Avenue); spring roll, confirmed
    # via Menupages/the restaurant's own site. Owned by a family that
    # also runs separately-branded concepts (Aura Thai, Aceluck, Q2),
    # not multiple "Zoob Zib" locations. Confirmed open.
    "ZOOB ZIB THAI NOODLE BAR": 895,
    # Hell's Kitchen Caribbean spot (449 West 51st Street); fried
    # plantains (tostones), confirmed via Restaurantguru/Zmenu.
    # Confirmed single location, confirmed open.
    "ZORALIE": 300,
    # Hudson Yards-area Mediterranean spot (438 West 33rd Street); raw
    # oyster (per piece), confirmed via the restaurant's own lunch
    # menu. Run by the Quality Branded restaurant group (Don Angie, Bad
    # Roman, ...) but this is their only Zou Zou's location. Confirmed
    # open.
    "ZOU ZOU'S": 500,
    # Upper West Side Middle Eastern spot (2715 Broadway, formerly
    # "Jerusalem Restaurant" at the same address); falafel sandwich,
    # confirmed via DoorDash (the restaurant's own site lists a higher
    # $7.50 -- using the lower, corroborated delivery-platform price).
    # Confirmed single location, confirmed open.
    "ZURNA": 650,
}


def clear_implausible_prices(conn: psycopg.Connection) -> dict[str, int]:
    """Set spots back to unknown where an earlier run gave them a price under
    MIN_MEAL_CENTS; return {name: rows_cleared}. Community prices are left alone."""
    cleared: dict[str, int] = {}
    with conn.cursor() as cur:
        for name, price_cents in PRICES.items():
            if is_plausible_meal_price(name, price_cents):
                continue
            cur.execute(
                """
                update public.food_spots
                set typical_meal_price_cents = null,
                    price_source = 'unknown',
                    updated_at = now()
                where name = %(name)s
                  and price_source = 'hand_checked'
                  and typical_meal_price_cents = %(price_cents)s
                """,
                {"name": name, "price_cents": price_cents},
            )
            if cur.rowcount:
                cleared[name] = cur.rowcount
    return cleared


def apply_independent_prices(conn: psycopg.Connection) -> dict[str, int]:
    """Update matching spots; return {name: rows_updated} for names that matched.
    Prices that fail is_plausible_meal_price are skipped."""
    updated: dict[str, int] = {}
    with conn.cursor() as cur:
        for name, price_cents in PRICES.items():
            if not is_plausible_meal_price(name, price_cents):
                continue
            cur.execute(
                """
                update public.food_spots
                set typical_meal_price_cents = %(price_cents)s,
                    price_source = 'hand_checked',
                    updated_at = now()
                where name = %(name)s
                  and status = 'active'
                """,
                {"name": name, "price_cents": price_cents},
            )
            if cur.rowcount:
                updated[name] = cur.rowcount
    return updated


def main() -> None:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("DATABASE_URL is not set; see api/.env.example", file=sys.stderr)
        raise SystemExit(1)

    with psycopg.connect(database_url, autocommit=False) as conn:
        cleared = clear_implausible_prices(conn)
        updated = apply_independent_prices(conn)
        conn.commit()

    total = sum(updated.values())
    for name, count in sorted(updated.items(), key=lambda kv: -kv[1]):
        print(f"  {name}: {count}")
    skipped = [n for n, c in PRICES.items() if not is_plausible_meal_price(n, c)]
    unmatched = [
        name for name in PRICES if name not in updated and name not in skipped
    ]
    if unmatched:
        print(f"No matching active rows for: {', '.join(unmatched)}")
    print(f"Updated {total} spots across {len(updated)} independent businesses.")
    print(
        f"Skipped {len(skipped)} prices under ${MIN_MEAL_CENTS / 100:.0f} "
        f"(not a meal); set {sum(cleared.values())} spots back to unknown."
    )


if __name__ == "__main__":
    main()
