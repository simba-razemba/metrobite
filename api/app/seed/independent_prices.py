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
"""

from __future__ import annotations

import os
import sys

import psycopg

# name (as stored in food_spots.name) -> typical meal price, in cents.
PRICES: dict[str, int] = {
    # Dollar/dollar-fifty slice shops: price is a 2-slice order, the realistic
    # "meal" at a counter that sells by the slice. Researched Nov 2026: the
    # $1 NYC slice is functionally gone (2 Bros raised to $1.50-$2 in 2023);
    # surviving budget counters cluster at $1.50-$2/slice.
    "$1 PIZZA": 300,
    "$1.50 DELICIOUS PIZZA": 300,
    "$1.50 FRESH PIZZA": 300,
    "$1.50 HOT PIZZA": 300,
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
    "375 CHICKEN": 1400,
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
    # Taiwanese bakery-cafe chain; two grab-and-go buns, ~$3 each.
    "85°C BAKERY CAFE": 600,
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
    # True single/two-location independents (not mini-chains), researched
    # individually against their own current menus -- a slower pass than
    # the mini-chain batches above, but closer to what the proposal meant
    # by "hand-checked independent spots."
    # Israeli cafe, 2 NYC locations (Greenwich Village, Williamsburg); hummus.
    "12 CHAIRS CAFE": 1200,
    # West Village fish-and-chips shop; a fish order (usually with chips).
    "A SALT & BATTERY": 1395,
    # Japanese ramen restaurant, 2 NYC locations; signature Yuzu Shio bowl.
    "AFURI RAMEN & DUMPLING": 2070,
    # Flushing Taiwanese food-court counter; a rice dish (House Mixed Pork).
    "8090 TAIWAN CUISINE": 1200,
    # Flushing Fuzhounese quick-bite spot; their advertised $9.99 combo.
    "A BITE OF FUZHOU": 999,
    # Lower Manhattan sushi spot; 2-roll lunch special (with soup/salad).
    "AKIMOTO SUSHI": 1395,
    # Chinatown Shanghainese spot open since 1963; 8 soup dumplings.
    "456 NEW SHANGHAI RESTAURANT": 875,
    # Harlem soul-food institution (since 1998); a fried-chicken entree
    # (The President Barack Obama), not the pricier chicken & waffles special.
    "AMY RUTH'S": 1495,
    # Famous NYC pizzeria; a regular slice + their signature artichoke slice.
    "ARTICHOKE BASILLE'S": 1090,
    # Bed-Stuy Trinidadian counter; bake with saltfish.
    "A & A BAKE AND DOUBLE SHOP": 800,
    # Washington Heights Thai restaurant; pad thai.
    "888 HUDSON THAI": 1695,
    # Washington Heights Ethiopian restaurant; cheapest full entree
    # (spicy misir wot), not the pricier combo platters.
    "ADDEY ABABA ETHIOPIAN CUISINE": 1900,
    # Halal restaurant; a shawarma sandwich (menu/pricing varies somewhat
    # by location under this name, used a representative sandwich price).
    "AL AQSA RESTAURANT & SWEETS": 1099,
    # Prospect Heights Chinese restaurant (357 Franklin Ave, address
    # confirms match); roast pork fried rice.
    "357 HONG KONG CAFE": 975,
    # Astoria artisanal pizzeria; two classic NYC slices.
    "ANDREW BELLUCCI'S PIZZERIA": 700,
    # Caribbean roti chain, several Brooklyn/Queens locations under this
    # name; chicken roti (consistent across locations' delivery menus).
    "ALI ROTI": 1100,
    # Jackson Heights Nepali/Thakali restaurant; cheapest full entree
    # (vegetable dhendo), not their pricier thali sets.
    "ANNAPURNA THAKALI KITCHEN": 1300,
    # Astoria Venezuelan arepa spot; cheapest filled arepa (Carne Mechada).
    "AREPAS CAFE": 1100,
    # Bronx Bangladeshi restaurant (near Church Av); goat curry with rice.
    "BANGLA GARDEN RESTAURANT": 899,
    # Brooklyn Thai restaurant (Church Ave); pad thai.
    "AM THAI BISTRO": 1900,
    # Ghanaian restaurant; cheapest full dish (jollof rice with stew).
    "AKWAABA RESTAURANT": 1895,
    # Sheepshead Bay Turkish restaurant; a lamb gyro.
    "ANATOLIAN GYRO RESTAURANT": 1900,
    # Jackson Heights Mexican (Pueblan) spot; two tacos.
    "AQUI EN BELLA PUEBLA": 1000,
    # Williamsburg vegan Chinese restaurant; a noodle soup (BBQ "roast pork").
    "AMITUOFO": 1450,
    # Jackson Heights North Indian restaurant; cheapest curry (channa masala).
    "ANGEL INDIAN RESTAURANT": 1699,
    # Bangladeshi sweets/restaurant, 2 locations (incl. Church Ave); chicken
    # biryani.
    "ABDULLAH SWEETS & RESTAURANT": 899,
    # Bed-Stuy Chinese takeout counter; fried half chicken.
    "A FEI CHINESE RESTAURANT": 500,
    # Halal Indian/Chinese spot; a chowmein dish (menu found under a closely
    # related name, "Asian Halal Kitchen Grilling" -- used its pricing as the
    # best available match rather than leaving this unpriced).
    "ASIAN HALAL KITCHEN": 1199,
    # Cheap Mexican deli/taqueria; a basic single taco (chorizo/chicken/
    # bistec/al pastor), corroborated across two independent delivery-
    # platform listings since the business has no official site.
    "ANTOJITOS MEXICANOS DELI": 400,
    # Crown Heights wood-fired Neapolitan pizzeria; cheapest personal pizza
    # (Marinara), not a per-slice price (they serve whole pies).
    "BARBONCINO PIZZA": 1200,
    # Fort Greene Ethiopian restaurant; a vegetable main (tikil gomen).
    "BATI ETHIOPIAN KITCHEN": 1900,
    # Boerum Hill artisan bakery (also a Franklin Ave location); a croissant.
    "BIEN CUIT": 685,
    # Prospect Heights Mexican-Indian fusion restaurant; cheapest 2-taco
    # order (Chicken Tinga).
    "ALTA CALIDAD": 1600,
    # Boerum Hill Middle Eastern restaurant; a falafel sandwich.
    "BEDOUIN TENT": 1000,
    # Crown Heights Nigerian suya restaurant; cheapest suya bowl.
    "BROOKLYN SUYA": 2100,
    # East New York Bangladeshi restaurant; chicken curry.
    "BOITHAK KHANA KITCHEN & SWEETS": 800,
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
    # East Village Italian restaurant, famous for tableside cheese-wheel
    # pasta; the signature Tonnarelli Cacio e Pepe.
    "CACIO & PEPE": 2600,
    # UES fine-dining French restaurant (Daniel Boulud); menu is
    # prix-fixe-dominant rather than priced per dish -- used a mid-range
    # entree price as the representative figure, not the $95 dinner
    # prix fixe or the $60-80 full entree range (flagged as an estimate).
    "CAFE BOULUD": 7500,
    # UWS French bistro; steak frites.
    "CAFE LUXEMBOURG": 5600,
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
    # Long Island City Michelin-starred Mexican restaurant; Mole de
    # Piaxtla (chicken in traditional Puebla mole).
    "CASA ENRIQUE": 2700,
    # Lower East Side brunch institution; wild Maine blueberry pancakes,
    # confirmed directly on the restaurant's own current menu.
    "CLINTON ST. BAKING COMPANY": 2000,
    # East Village cheap hot dog stand (hidden speakeasy behind it); a
    # basic Crif Dog, confirmed directly on the restaurant's own
    # current menu.
    "CRIF DOGS / PLEASE DON'T TELL": 475,
    # Flatiron Michelin 3-star restaurant (plant-based tasting menu);
    # prix-fixe-only, no a la carte -- the tasting menu itself is the
    # "typical meal." Corroborated across multiple menu-aggregator sites,
    # not confirmed directly on the restaurant's own site.
    "ELEVEN MADISON PARK": 38500,
    # Iconic NYC bagel shop (1st Ave / Grand Central); a bagel with lox
    # spread, not their pricier loaded signature sandwich or the cheapest
    # plain bagel.
    "ESS -A- BAGEL": 750,
    # Nolita small-plates New American restaurant; their signature shared
    # plate (ricotta dumplings) -- small-plates format has no single
    # "entree" price, used the most-cited signature dish.
    "ESTELA": 3200,
    # Greenpoint brunch/dinner restaurant; their burger.
    "FIVE LEAVES": 2300,
    # Coney Island Italian restaurant (since 1907); chicken parmigiana.
    # Chinatown, Manhattan Cantonese roast-meats institution (Bourdain
    # favorite); Roast Pork on Rice, confirmed directly on the
    # restaurant's own current menu page.
    "GREAT N.Y. NOODLETOWN": 950,
    "GARGIULO'S": 2600,
    # Chinatown dim sum restaurant (18 East Broadway); the cheapest
    # tier of steamed/fried dim sum items, confirmed directly on the
    # restaurant's own current menu.
    "GOLDEN UNICORN GOURMET": 589,
    # Iconic UWS hot dog stand; their own long-advertised "Recession
    # Special" combo (2 hot dogs + a tropical drink).
    "GRAY'S PAPAYA 72 BROADWAY": 750,
    # Greenpoint seafood restaurant/market; their lobster roll.
    "GREENPOINT FISH & LOBSTER CO.": 2700,
    # Koreatown Korean vegetarian restaurant (shoes-off, floor seating);
    # a bibimbap.
    "HANGAWI": 2600,
    # Chinatown, Manhattan old-school cheap Cantonese restaurant (since
    # 1968, cash-only, no official site); Young Chow Fried Rice,
    # corroborated across multiple independent secondhand menu
    # listings that agree on this price.
    "HOP KEE": 825,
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
    # Gowanus Brooklyn Korean BBQ and small-plates restaurant; the Insa
    # Fried Chicken, confirmed directly on the restaurant's own current
    # menu.
    "INSA": 2500,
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
    # DUMBO, Brooklyn coal-fired pizzeria (Patsy Grimaldi's namesake
    # spot); individual-size Margherita pizza -- they sell whole pies
    # only, no slices -- corroborated across multiple independent
    # secondhand sources since there's no official pricing page.
    "JULIANA'S PIZZA": 1200,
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
    # Lower East Side Greek restaurant; the lamb chops, confirmed
    # directly on the restaurant's own current menu.
    "KIKI'S": 3125,
    # Greek grill/rotisserie spot, Lower East Side (121 Division Street,
    # distinct business from "Kiki's" above); a pork or chicken
    # souvlaki stick, corroborated across two independent secondhand
    # sources.
    "KIKI'S GRILL & ROTISSERIE (#2)": 300,
    # Williamsburg/LES modern Chinese restaurant; the Dan Dan Mian,
    # confirmed directly on the restaurant's own current menu.
    "KINGS COUNTY IMPERIAL": 1300,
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
    # Astoria, Queens famous cheap halal food spot; a basic Falafel
    # Sandwich, corroborated across two independent secondhand sources.
    "KING OF FALAFEL & SHAWARMA": 1039,
    # Williamsburg Italian (chef Missy Robbins); the mafaldini pasta, a
    # signature dish -- Lilia publishes no prices on its own site, so this
    # is from aggregator menu listings, corroborated across two sources.
    "LILIA": 2800,
    # Carroll Gardens cash-only, no-reservations pizzeria; a large pie,
    # corroborated across multiple aggregator listings.
    "LUCALI": 3200,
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
    # West Village American bistro; the daily grilled & filleted fish, a
    # representative dinner entree, from the restaurant's own posted
    # menu.
    "THE LITTLE OWL": 3900,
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
    # Williamsburg, Brooklyn independent taqueria; a standard taco
    # (onions, cilantro, guacamole), corroborated across Yelp and
    # delivery-platform listings.
    "LA TAQUERIA": 600,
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
    # Chinatown (45 Mott St, chef Danny Bowien); Mapo Tofu, a representative
    # shareable main -- note this is the current pop-up-inside-Cha Kee
    # incarnation of the restaurant (the original LES location closed
    # years ago); price from a DoorDash delivery listing, not an official
    # site menu.
    "MISSION CHINESE FOOD / BASEMENT": 2200,
    # Williamsburg oyster bar/cocktail den; a chef's-choice dozen oysters,
    # the closest thing to a "typical meal" at a raw bar with no entrees --
    # corroborated across two independent searches, but not confirmed
    # against the restaurant's own (PDF-only) menu.
    "MAISON PREMIERE": 4600,
    # Williamsburg pasta restaurant (chef Missy Robbins' second spot);
    # a representative handmade pasta main -- Misi publishes no prices on
    # its own site, so this is an aggregator-sourced estimate within the
    # consistently-reported $24-$32 pasta range.
    "MISI": 2800,
    # Danny Meyer's Roman trattoria (relocated from the Gramercy Park
    # Hotel, which is closed for renovation); Tonnarelli a Cacio e Pepe,
    # corroborated across two independent aggregator searches ($16-$17).
    "MAIALINO / VICINO": 1700,
    # West Village cheap no-frills Italian trattoria; spaghetti alla
    # chitarra, corroborated across two independent menu-aggregator
    # listings since the restaurant has no official pricing site.
    "MALATESTA TRATTORIA": 1400,
    # Boerum Hill, Brooklyn Montreal-style smoked meat deli; the basic
    # regular Smoked Meat sandwich, confirmed directly on the
    # restaurant's own current menu.
    "MILE END DELICATESSEN": 2100,
    # Upper East Side pizzeria (965 Lexington Ave, Manhattan); a regular
    # cheese slice, confirmed on two corroborating ordering platforms.
    "MARIELLA PIZZA": 599,
    # Park Slope, Brooklyn Indian restaurant (DOHMH address confirms this
    # location, not the East Village); Butter Chicken, from aggregator
    # listings.
    "MASALAWALA & SONS": 2300,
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
    # Woodhaven, Queens historic dive bar (since 1829, claims to be
    # NYC's oldest continuously operating bar); a basic burger,
    # corroborated across two independent secondhand sources quoting a
    # tight $6.95-$8.00 band despite varying menu-name wording.
    "NEIR'S TAVERN": 700,
    # Chinatown, Manhattan well-known cheap Vietnamese restaurant; Pho
    # Tai (basic/cheapest beef pho), corroborated on the restaurant's
    # own site and a menu-aggregator listing.
    "NHA TRANG ONE": 1195,
    # Historic Chinatown dim sum parlor (13 Doyers Street) -- same
    # business as "Nom Wah Tea Parlor," America's oldest dim sum parlor
    # since 1920; the Original Egg Roll, confirmed via Yelp's menu
    # listing and corroborated by delivery-platform aggregator pricing.
    "NOM WAH RESTAURANT": 850,
    # Lower East Side restaurant (217 Bowery); Steak Au Poivre, a
    # mid-range entree, confirmed on the restaurant's own current menu
    # PDF.
    "MAISON NUR": 5900,
    # West Village Italian trattoria (Keith McNally); Tagliatelle alla
    # Bolognese, confirmed directly on the restaurant's own current menu.
    "MORANDI": 2500,
    # Williamsburg French-American restaurant; Faroe Island Salmon,
    # confirmed directly on the restaurant's own current menu.
    "MEADOWSWEET": 3800,
    # Seaport smash-burger spot; the Single Dip burger, confirmed
    # directly on the restaurant's own current menu.
    "MISTER DIPS": 995,
    # Long Island City waterfront Italian restaurant (Michelin-starred);
    # Spaghetti and Wagyu Meatballs, confirmed directly on the
    # restaurant's own current menu.
    "MAIELLA": 3600,
    # Fort Greene/Clinton Hill Israeli-Mediterranean restaurant; the
    # Hanger Steak, confirmed directly on the restaurant's own current
    # menu.
    "MISS ADA": 3300,
    # Tribeca Portuguese-Chinese restaurant/bar; the Grilled Skirt
    # Steak, confirmed directly on the restaurant's own current menu.
    "MACAO TRADING COMPANY": 3900,
    # Famous Brooklyn Heights neighborhood Italian restaurant, cash-only
    # with no website; Grilled Sliced Chicken Breast with garden salad,
    # corroborated across multiple independent aggregator listings.
    "NOODLE PUDDING": 2000,
    # Flatiron Michelin-starred Korean tasting-menu restaurant; the
    # 5-course dinner prix-fixe -- converging recent press/review sources
    # cite $155, flagged since direct official-site confirmation wasn't
    # possible and one account noted a recent increase from $150.
    "OIJIMI": 15500,
    # Greenpoint Michelin-starred Mexican restaurant; Pollo a las Brazas
    # (grilled chicken), a representative single-entree main, confirmed
    # on the restaurant's own current menu -- flagged only because many
    # diners actually order shared tacos instead of a single main.
    "OXOMOCO": 5900,
    # Williamsburg two-concept space (Japanese breakfast by day, ramen by
    # night); the Standard Ichiju Sansai breakfast set, the signature
    # daytime offering -- aggregator-sourced, official site blocked
    # direct fetch.
    "OKONOMI / YUJI RAMEN": 3000,
    # Midtown seafood restaurant; the Seared Halibut, confirmed directly
    # on the restaurant's own current dinner menu.
    "OCEANA": 5400,
    # Fort Greene Mediterranean tavern; the Orecchiette Pasta, priced via
    # the restaurant's own linked Toast ordering page, corroborated by a
    # second independent source.
    "OLEA": 2300,
    # Upper East Side French brasserie; Herb-roasted Heritage Chicken,
    # confirmed directly on the restaurant's own current dinner menu.
    "ORSAY": 3800,
    # Theater District Italian restaurant (since 1983); Pappardelle
    # Bolognese, confirmed directly on the restaurant's own current
    # menu.
    "ORSO": 3000,
    # Tribeca French-American bistro (since 1980); the Odeon Burger,
    # confirmed directly on the restaurant's own current dinner menu.
    "THE ODEON": 2900,
    # Tribeca New American restaurant in a townhouse; the tasting menu,
    # confirmed directly on the restaurant's own current menu.
    "ONE WHITE STREET": 12500,
    # Meatpacking District French bistro; Bar Steak Frites, confirmed on
    # the restaurant's own current menu.
    "PASTIS": 4100,
    # Historic Midtown Italian restaurant (Sinatra's favorite, NOT the
    # Patsy's Pizzeria chain); Spaghetti and Meatballs, corroborated
    # across two independent searches.
    "PATSY'S ITALIAN RESTAURANT": 3200,
    # Historic Gramercy tavern, one of NYC's oldest bars; the Gramercy
    # Burger with fries, sourced from the restaurant's own online
    # ordering platform.
    "PETE'S TAVERN": 2500,
    # World-famous Williamsburg steakhouse; the Steak for Two (Porterhouse),
    # their signature order -- Peter Luger deliberately publishes no
    # prices anywhere, so this is a flagged estimate from the
    # most-consistently-cited current figure across aggregators.
    "PETER LUGER STEAKHOUSE": 14790,
    # Williamsburg fried chicken/biscuits restaurant; the Fried Chicken
    # Box (3pc bone-in, biscuit, side), confirmed on the restaurant's own
    # current menu.
    "PIES-N-THIGHS": 2000,
    # Park Slope/Prospect Heights second location of the same chicken/
    # biscuits restaurant, sharing the same menu per the restaurant's own
    # site.
    "PIES 'N' THIGHS": 2000,
    # West Village Italian restaurant; the pan-fried organic chicken
    # breast (Pollo alla Milanese), confirmed directly on the
    # restaurant's own current dinner menu PDF.
    "PALMA": 4100,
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
    # Ralph Lauren's Upper East Side restaurant; the signature Polo Bar
    # Burger, confirmed directly on the restaurant's own current dinner
    # menu PDF.
    "THE POLO BAR": 3800,
    # Upper East Side/Carnegie Hill Italian restaurant; breaded chicken
    # breast with arugula and tomato salad (Petto di Pollo Milanese),
    # confirmed directly on the restaurant's own current menu.
    "PAOLA'S": 3800,
    # Greenpoint, Brooklyn cheap NY-style slice shop (spinoff of Paulie
    # Gee's); plain cheese slice, corroborated across multiple
    # independent secondhand sources since there's no official pricing
    # page.
    "PAULIE GEE'S SLICE SHOP": 350,
    # Historic Midtown restaurant next to Carnegie Hall; Chicken Kiev,
    # their classic signature dish, corroborated across two independent
    # searches.
    "THE RUSSIAN TEA ROOM": 3800,
    # Upper West Side modern Chinese/dim sum restaurant; "Pac Man" Shrimp
    # Dumplings (4pcs), confirmed on the restaurant's own online ordering
    # menu for this specific (2170 Broadway) location -- other RedFarm
    # locations price the same dish differently.
    "REDFARM": 2100,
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
    # Sheepshead Bay, Brooklyn no-frills seafood/clam bar institution;
    # Little Necks (half dozen), the cheapest raw clam item, confirmed
    # directly on the restaurant's own current menu.
    "RANDAZZO'S CLAM BAR": 1250,
    # Ditmas Ave, Brooklyn pizzeria (a distinct business from Randazzo's
    # Clam Bar); a regular cheese slice, corroborated across two
    # independent secondhand sources since no official site was found.
    "RANDAZZO'S PIZZA": 400,
    # Famous 24-hour East Village candy store/counter (since 1974), 113
    # Avenue A; the classic egg cream, corroborated across multiple
    # delivery-platform listings.
    "RAY'S CANDY STORE": 400,
    # Upscale DUMBO/Brooklyn Bridge riverside restaurant, prix-fixe only
    # at dinner; the three-course fixed-price dinner, confirmed on the
    # restaurant's own current menu.
    "THE RIVER CAFE": 21500,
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
    # Boerum Hill, Brooklyn farm-to-table Northern Italian restaurant;
    # Whole Roasted Brook Trout with lemon, olives, chili flake,
    # confirmed directly on the restaurant's own current dinner menu
    # PDF.
    "RUCOLA": 3200,
    # Gowanus, Brooklyn bakery/restaurant; the Fried Chicken sandwich
    # (all-day menu), confirmed directly on the restaurant's own
    # current menu page.
    "RUNNER & STONE": 1550,
    # East Village Italian pizzeria/restaurant (build-your-own-pasta
    # concept); the dinner prix-fixe (family-style appetizers, wine/beer/
    # sangria, one main course), confirmed directly on the restaurant's
    # own current site.
    "SAN MARZANO": 5800,
    # West Village omakase sushi restaurant (chef Daisuke Nakazawa, of
    # "Jiro Dreams of Sushi"); the 21-course counter omakase, confirmed
    # via a recent, reputable food-press review.
    "SUSHI NAKAZAWA": 19000,
    # Legendary Harlem soul food restaurant; Waffle with Harlem Style
    # Fried Chicken, confirmed directly on the restaurant's own current
    # menu page.
    "SYLVIA'S": 2400,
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
    # Woodside, Queens famous cheap/authentic Thai restaurant; Pad
    # Thai, corroborated across two independent delivery-platform
    # listings (a stale Yelp listing of $15.25 was outvoted).
    "SRIPRAPHAI": 1675,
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
    # Sunset Park, Brooklyn cheap Mexican taqueria; a basic single taco
    # (steak/chicken/pork), corroborated across two independent
    # secondhand sources (a conflicting $3.50 Yelp listing was outvoted
    # 2-to-1).
    "TACOS EL BRONCO": 250,
    # Sunset Park, Brooklyn cheap taqueria; a basic grilled chicken
    # taco, corroborated across two independent secondhand sources
    # (an older 2017 blog figure of $1.50-$2.50 reflects price
    # inflation over time, not a true conflict).
    "TACOS MATAMOROS": 300,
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
    # Bay Ridge, Brooklyn Middle Eastern/Palestinian restaurant (DOHMH
    # lists it under its catering license, same address as the
    # well-known Tanoreen restaurant); Mediterranean Grilled Chicken,
    # confirmed directly on the restaurant's own current menu.
    "TANOREEN CATERERS": 2800,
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
    # Vinegar Hill, Brooklyn American restaurant; Cast Iron Chicken, a
    # signature dish, confirmed directly on the restaurant's own current
    # dinner menu.
    "VINEGAR HILL HOUSE": 3900,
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
    # Astoria, Queens Italian trattoria; Wild Boar Lasagna (boar & beef
    # bolognese, ricotta, mozzarella, grana padano), confirmed directly
    # on the restaurant's own current menu.
    "VESTA TRATTORIA & WINE BAR": 2600,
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
    # West Village Viennese-inspired wine bar and cocktail bar, Wallsé's
    # casual sister location; Mushroom Spätzle (corn, peas, chives),
    # confirmed directly on the restaurant's own current menu.
    "WALLSE NEXT DOOR": 2000,
    # Lower East Side Thai restaurant focused on Bangkok street
    # cuisine; Pad Thai, corroborated across multiple independent
    # secondhand menu listings since the official site has no
    # accessible menu.
    "WAYLA": 2200,
    # Lower East Side natural-wine bar and small-plates restaurant;
    # Beef Tartare (umeboshi, walnut pesto, potato crisp), confirmed
    # directly on the restaurant's own current menu page.
    "WILDAIR": 2300,
    # West Village gastropub; Fried Chicken Sandwich, confirmed
    # directly on the restaurant's own current dinner menu.
    "WILFIE & NELL": 1900,
    # East Williamsburg Taiwanese-American restaurant; Lu Rou Fan
    # (braised pork rice), confirmed directly on the restaurant's own
    # current dinner menu.
    "WIN SON": 1700,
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
    "XIXA": 5500,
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
    # Arthur Avenue, Bronx Italian trattoria (chef Roberto Paciullo);
    # Pasta al Forno (baked rigatoni with meatballs, sopressata,
    # ricotta, mozzarella, egg, tomato sauce), confirmed directly on
    # the restaurant's own current menu.
    "ZERO OTTO NOVE TRATTORIA": 2995,
    # Historic German restaurant in Glendale, Queens; the Wienerschnitzel,
    # confirmed directly on the restaurant's own current menu.
    "ZUM STAMMTISCH": 3100,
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
    # Red Hook, Brooklyn Italian hero/sandwich shop institution (since
    # 1922); the Vinnie Barbarino hot hero (sausage & peppers), the
    # cheapest hot hero, confirmed directly on the restaurant's own
    # current menu.
    "DEFONTE'S SANDWICH SHOP": 895,
    # Historic Financial District steakhouse (since 1837); the signature
    # Delmonico Ribeye (18oz), confirmed directly on the restaurant's own
    # current menu.
    "DELMONICO'S": 9500,
    # Midwood, Brooklyn legendary cheap slice pizzeria (operating
    # since 1965); regular cheese slice, corroborated across multiple
    # independent secondhand menu listings since the official site
    # has no pricing.
    "DI FARA PIZZERIA": 600,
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
    # Michelin-starred Williamsburg French/Italian brasserie; Ocean
    # Trout, a representative mid-range main, confirmed directly on the
    # restaurant's own current dinner menu.
    "FRANCIE": 4400,
    # Historic Lower East Side American tavern (in Freeman Alley);
    # Heritage Pork Chop, confirmed directly on the restaurant's own
    # current menu.
    "FREEMANS": 4700,
    # Midtown/Times Square pizzeria (736 7th Avenue) -- one of several
    # unrelated businesses using the "Ray's" name after the historic
    # trademark dispute; a basic cheese slice, corroborated across two
    # independent review sources.
    "FAMOUS RAY'S PIZZA": 350,
    # West Village American bistro; Grilled Chicken with Cabbage and
    # Anchovy Dressing, a representative mid-range main, confirmed
    # directly on the restaurant's own current dated (November 2026)
    # dinner menu PDF.
    "FEDORA": 3800,
    # Momofuku's (David Chang) fried chicken sandwich fast-casual spot;
    # the basic Spicy Fried Chicken Sandwich (not a meal/combo),
    # corroborated across two independent secondhand sources.
    "FUKU": 800,
    # Fort Greene/Clinton Hill, Brooklyn doughnut shop; the Classic Glaze
    # doughnut, confirmed directly on the shop's own official menu.
    "FAN FAN DOUGHNUTS": 425,
    # Flatiron District New American restaurant (Danny Meyer); the Tavern
    # Burger from the casual Tavern side, confirmed directly on the
    # restaurant's own current menu.
    "GRAMERCY TAVERN": 3600,
    # Michelin-starred Midtown French/Alsatian fine dining (Bryant Park);
    # the dinner 3-course prix fixe, confirmed directly on the
    # restaurant's own current menu.
    "GABRIEL KREUTHER": 20000,
    # DUMBO coal brick-oven pizzeria, famous for its no-slices policy; a
    # 16-inch Traditional pizza, confirmed directly on the restaurant's
    # own current menu.
    "GRIMALDI'S PIZZERIA": 2400,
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
    # Red Hook Brooklyn barbecue restaurant; a half pound of sliced
    # brisket, confirmed directly on the restaurant's own current menu.
    "HOMETOWN BAR-B-QUE": 2000,
    # Harlem gastropub; the Truffle Burger, confirmed directly on the
    # restaurant's own current menu.
    "HARLEM TAVERN": 1900,
}


def apply_independent_prices(conn: psycopg.Connection) -> dict[str, int]:
    """Update matching spots; return {name: rows_updated} for names that matched."""
    updated: dict[str, int] = {}
    with conn.cursor() as cur:
        for name, price_cents in PRICES.items():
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
        updated = apply_independent_prices(conn)
        conn.commit()

    total = sum(updated.values())
    for name, count in sorted(updated.items(), key=lambda kv: -kv[1]):
        print(f"  {name}: {count}")
    unmatched = [name for name in PRICES if name not in updated]
    if unmatched:
        print(f"No matching active rows for: {', '.join(unmatched)}")
    print(f"Updated {total} spots across {len(updated)} independent businesses.")


if __name__ == "__main__":
    main()
