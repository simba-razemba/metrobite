# Final Project Proposal: MetroBite

## Team

| Role | Name | YU Email | YU Banner ID |
| --- | --- | --- | --- |
| Member | Simbarashe Razemba | srazemba@mail.yu.edu | 800778700 |
| Member | Ingrid Razemba | irazemba@mail.yu.edu | 800778680 |
| Member | Mziwandile Moyo | Mmoyo1@mail.yu.edu | 800782653 |

## Project Title

MetroBite: Find Cheap, Good Food Near Your Subway Stop (Built for NYC Students on a Budget)

## Abstract

Most NYC students eat out a lot, and doing that on a student budget is harder than it sounds. You usually know two or three cheap places near home or campus, and anywhere else is a gamble that can turn into a $16 meal you didn't enjoy. MetroBite is a mobile-friendly web app that maps affordable food to subway stations, so students can answer one simple question: "What can I eat near this station for under $10?" Students can type a request in plain English, such as "vegan lunch under $10 near Union Square," and an AI assistant turns it into filters they can adjust. A second assistant puts together a weekly meal plan around each student's classes, commute and budget. Students can also save favorites and add or correct listings, so the guide gets better the more people use it. We will start with NYC Open Data on subway stations and restaurant inspections, plus about 300 affordable spots we check by hand. We will build the app with AI coding assistants and keep track of how those tools help, and where they don't.

## Problem and Product Concept

Many NYC students eat away from home, but the apps they have weren't built for the way they decide where to eat. Google Maps shows too many options and has no real budget filter, Yelp tends to bury cheap places, and nobody wants to jump between several apps in the gap between classes. In practice, the decision is simple and local: a student is standing near a subway station with about 40 minutes and $10 and wants something good within a short walk.

MetroBite is built for that moment, with four core features:

1. **Find food by station and budget.** Students pick a subway station (or let the app find the nearest one), set a price limit, and see affordable spots within a short walk on a map and in a list. Each listing shows its city health grade.
2. **Search in plain English.** A request like "halal under $12 near Jay St, open late" is turned into filters by an AI assistant, and the student can check and tweak them before searching.
3. **Weekly budget meal plan.** Students enter their class schedule, commute and weekly food budget, and an AI assistant drafts a meal plan using affordable spots along their route. They can edit it before saving.
4. **Community recommendations.** Students can save favorites, add new spots and flag places that have closed or have wrong details, which keeps the guide accurate over time.

Each student has an account that holds their favorites and their meal plan. Since nothing in the app is tied to one school, we plan to test it with students at our own campus and at a nearby one to show it works in different parts of the city.

## Proposed Approach

**System architecture.** We will build a mobile-first web app, backed by a small Python service that runs the AI features. Both share one database.

**Data and safeguards.** The database is the single source of truth for users, food spots, favorites, reports and meal plans, and search results always come from those records. The AI assistants can only suggest filters or meal plans, and nothing is saved until the student reviews and confirms it.

**Simplified data model.** The main tables are:

- `users` (name, school, budget)
- `subway_stations` (name, lines, coordinates)
- `food_spots` (name, cuisine, price level, address, distance from the station, hours, dietary tags, source)
- `favorites` (user, spot)
- `community_reports` (spot, issue, status)
- `meal_plans` (user, week, entries)

### The three smart features

- **Plain-English search.** An LLM with structured JSON output reads the student's request and turns it into specific filters: station, maximum price, cuisine, dietary tags and opening hours. The student can review or change them before the search runs. One well-tested prompt does the job of a long list of handwritten matching rules.
- **Budget meal-plan assistant.** An LLM drafts a week of meals that fits the student's budget and class schedule. It can only pick from spots in the MetroBite database, so every suggestion is a real place we can verify. The student edits and approves the plan.
- **Ranked recommendations.** A scoring function orders results by walking distance, price, health grade, rating and how often similar students saved the spot. Each result comes with a short reason, like "4-minute walk, $8, saved by 12 students," so it's clear why it ranked where it did, and the ranking is easy to test.

## Tech Stack

| Layer | Tools |
| --- | --- |
| Front end | React with Next.js, Tailwind CSS, a map (MapLibre), and Recharts for budget views |
| Login and database | Supabase (login, PostgreSQL, row-level security so students see only their own data) |
| AI service | Python, FastAPI, one LLM API with structured JSON output (two endpoints: parse search, draft meal plan) |
| Seed data | NYC Open Data: MTA subway station locations and DOHMH restaurant inspection results (names, addresses, cuisine, health grades), plus a hand-checked list of ~300 affordable spots with prices |
| Location | Browser geolocation to find the nearest station |
| Hosting | Vercel (web app), Render (Python service) |
| Test data and quality | pytest for the API and scoring logic, Playwright end-to-end tests |

## Success Criteria

- **Speed:** A student can open the app and see nearby spots under $10 in less than 30 seconds.
- **Search accuracy:** The AI search assistant gets the filters right for at least 45 of 50 test requests (90%).
- **No made-up places:** Every meal-plan suggestion points to a real spot in our database, with zero invented places during testing.
- **Reporting:** A student can flag a closed spot in under 15 seconds, and flagged spots stop showing up in search results.
- **Testing:** Automated tests cover sign-up, searching, saving a favorite and generating a meal plan. We will also run a usability test with at least 10 classmates to learn what works and what is confusing.

## Team Roles and Timeline

Each of us will own one part of the app from design through testing, and we will all review each other's pull requests.

| Member | Owns |
| --- | --- |
| Simbarashe Razemba | Data model, seed data pipeline, search and scoring API, recommendations, final report |
| Ingrid Razemba | Student side: login, search screen with map and filters, AI search assistant, favorites and "my spots" |
| Muziwandile Moyo | Budget meal-plan assistant, weekly plan view, community reports, campus settings |

**Workflow and schedule.** We will meet once a week and track tasks on a shared GitHub project board. The 12 weeks break into four phases:

- Weeks 1-3: data model and seed data
- Weeks 4-6: search, the map and login
- Weeks 7-9: the two AI assistants
- Weeks 10-12: polishing, testing, documentation and the final report

## AI-Assisted Development and Risk Management

**Using AI coding tools.** Claude and GitHub Copilot will write many of our first drafts, including the database schema, React components, the two LLM prompts, the scoring function and tests. We will review every change they suggest, keep a short log of prompts that worked and ones that didn't, and write up where AI sped us up and where we had to fix its output. (See `AI_LOG.md` at the repo root.)

### Risk Plan

| Risk | Mitigation |
| --- | --- |
| AI assistant invents spots or wrong filters | The meal planner can only use spots from our database, students confirm search filters before anything runs, and we test both against a fixed set of cases |
| Seed data is messy (closed places, wrong prices) | Start from city inspection records, which drop closed places, check prices for a hand-picked subset, and rely on community reports for corrections |
| Students don't contribute reports | Reporting takes one tap from a signed-in account, and we start with our own campus |
| No real users to test with | We are the first users, since all three of us eat in NYC every day, and we will also ask friends at a nearby campus |
| Scope creep with three members | **Must-haves:** stations, spots, search, map, favorites, both AI assistants, recommendations and reports. **Stretch goals:** alerts for new spots and deals, photos and student discounts |
