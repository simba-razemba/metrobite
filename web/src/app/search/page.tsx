"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import {
  fetchNearestStation,
  fetchSearchResults,
  getCurrentPosition,
  parseSearchQuery,
  type NearestStation,
  type SearchFilters,
  type SearchResults,
  type SearchSort,
} from "@/lib/api";
import { SpotsMap } from "@/components/SpotsMap";
import { FavoriteButton } from "@/components/FavoriteButton";
import { SpotCard } from "@/components/SpotCard";
import { ReportButton } from "@/components/ReportButton";
import { PriceSubmissionButton } from "@/components/PriceSubmissionButton";
import { createClient } from "@/lib/supabase/client";

type Step = "typing" | "reviewing" | "results";

function formatDollars(cents: number): string {
  return "~$" + (cents / 100).toFixed(2);
}

const SORT_OPTIONS: { value: SearchSort; label: string }[] = [
  { value: "best", label: "Best match" },
  { value: "distance", label: "Closest" },
  { value: "price", label: "Cheapest" },
];

const SORT_STORAGE_KEY = "metrobite.searchSort";

/** The student's last sort choice on this device (best match if none or unavailable). */
function loadSavedSort(): SearchSort {
  try {
    const saved = typeof window !== "undefined" ? localStorage.getItem(SORT_STORAGE_KEY) : null;
    return SORT_OPTIONS.some((o) => o.value === saved) ? (saved as SearchSort) : "best";
  } catch {
    return "best";
  }
}

export default function SearchPage() {
  const [userId, setUserId] = useState<string | null>(null);
  const [queryText, setQueryText] = useState("");
  const [filters, setFilters] = useState<SearchFilters | null>(null);
  const [maxPriceDollars, setMaxPriceDollars] = useState("");
  const [dietaryTagsText, setDietaryTagsText] = useState("");
  const [results, setResults] = useState<SearchResults | null>(null);
  const [step, setStep] = useState<Step>("typing");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [filtersFromAi, setFiltersFromAi] = useState(false);
  const [locating, setLocating] = useState(false);
  const [nearestStation, setNearestStation] = useState<NearestStation | null>(null);
  const [onlyNeedsPrice, setOnlyNeedsPrice] = useState(false);
  // Spots priced during this visit stay in the "Needs a price" view so the
  // student sees their thank-you instead of the card vanishing.
  const [pricedNow, setPricedNow] = useState<Set<string>>(new Set());
  const [sort, setSort] = useState<SearchSort>(loadSavedSort);
  // The filters behind the results on screen, so changing the sort can re-run them.
  const [lastFilters, setLastFilters] = useState<SearchFilters | null>(null);
  const [sorting, setSorting] = useState(false);
  // Hide spots whose hours say they're closed right now (unknown hours stay).
  const [openNow, setOpenNow] = useState(false);

  // Re-run the search on screen with a different order or open-now setting.
  async function rerunSearch(nextSort: SearchSort, nextOpenNow: boolean) {
    if (!lastFilters) return;
    setError(null);
    setSorting(true);
    try {
      setResults(await fetchSearchResults(lastFilters, nextSort, nextOpenNow));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setSorting(false);
    }
  }

  function handleSortChange(next: SearchSort) {
    if (next === sort) return;
    setSort(next);
    try {
      localStorage.setItem(SORT_STORAGE_KEY, next);
    } catch {
      // Storage unavailable (private mode): the choice just isn't remembered.
    }
    void rerunSearch(next, openNow);
  }

  function handleOpenNowToggle() {
    const next = !openNow;
    setOpenNow(next);
    void rerunSearch(sort, next);
  }

  // Show a student's price on the card straight away (the server sets the
  // spot's price to the median of submissions; for a first price that's it).
  function handlePriceSubmitted(spotId: string, priceCents: number) {
    setPricedNow((prev) => new Set(prev).add(spotId));
    setResults((prev) =>
      prev && {
        ...prev,
        spots: prev.spots.map((s) =>
          s.id === spotId && s.typical_meal_price_cents == null
            ? {
                ...s,
                typical_meal_price_cents: priceCents,
                price_source: "community",
                estimated_price_low_cents: null,
                estimated_price_cents: null,
                estimated_price_high_cents: null,
                reason: s.reason
                  .replace(/price unknown|\$\d+–\$\d+ est\./, formatDollars(priceCents))
                  .replace(", likely within budget", ""),
              }
            : s,
        ),
      },
    );
  }

  useEffect(() => {
    const supabase = createClient();
    supabase.auth
      .getUser()
      .then(({ data }) => setUserId(data.user?.id ?? null))
      .catch((err) => console.error("SearchPage getUser failed:", err));
  }, []);

  async function runParse(text: string) {
    setError(null);
    setLoading(true);
    try {
      const parsed = await parseSearchQuery(text);
      setFilters(parsed);
      setMaxPriceDollars(
        parsed.max_price_cents != null ? String(parsed.max_price_cents / 100) : "",
      );
      setDietaryTagsText(parsed.dietary_tags.join(", "));
      setOpenNow(Boolean(parsed.open_now));
      setFiltersFromAi(true);
      setStep("reviewing");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  function handleParse(event: FormEvent) {
    event.preventDefault();
    void runParse(queryText);
  }

  async function handleUseLocation() {
    setError(null);
    setLocating(true);
    try {
      const position = await getCurrentPosition();
      const station = await fetchNearestStation(
        position.coords.latitude,
        position.coords.longitude,
      );
      const locationFilters: SearchFilters = {
        station_query: station.name,
        max_price_cents: null,
        cuisine: null,
        dietary_tags: [],
      };
      const data = await fetchSearchResults(locationFilters, sort, openNow);
      setFilters(locationFilters);
      setLastFilters(locationFilters);
      setMaxPriceDollars("");
      setDietaryTagsText("");
      setFiltersFromAi(false);
      setNearestStation(station);
      setOnlyNeedsPrice(false);
      setPricedNow(new Set());
      setResults(data);
      setStep("results");
    } catch (err) {
      setStep("typing");
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLocating(false);
    }
  }

  // The landing page links here as /search?q=... or /search?near=me.
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const initialQuery = params.get("q")?.trim();
    const nearMe = params.get("near") === "me";
    if (!initialQuery && !nearMe) return;
    const timer = setTimeout(() => {
      if (nearMe) {
        void handleUseLocation();
      } else if (initialQuery) {
        setQueryText(initialQuery);
        void runParse(initialQuery);
      }
    }, 0);
    return () => clearTimeout(timer);
    // Deliberately only on first load: the URL is read once, with the
    // first-render sort choice; re-running on later renders would repeat it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function handleSkipToManualFilters() {
    setError(null);
    setFilters({ station_query: queryText || null, max_price_cents: null, cuisine: null, dietary_tags: [] });
    setMaxPriceDollars("");
    setDietaryTagsText("");
    setFiltersFromAi(false);
    setStep("reviewing");
  }

  async function handleSearch(event: FormEvent) {
    event.preventDefault();
    if (!filters) return;
    setError(null);
    setLoading(true);
    try {
      const confirmedFilters: SearchFilters = {
        ...filters,
        max_price_cents: maxPriceDollars ? Math.round(Number(maxPriceDollars) * 100) : null,
        dietary_tags: dietaryTagsText
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
      };
      const data = await fetchSearchResults(confirmedFilters, sort, openNow);
      setLastFilters(confirmedFilters);
      setNearestStation(null);
      setOnlyNeedsPrice(false);
      setPricedNow(new Set());
      setResults(data);
      setStep("results");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  const unpricedCount =
    results?.spots.filter((s) => s.typical_meal_price_cents == null).length ?? 0;

  return (
    <main className="mx-auto max-w-6xl px-4 py-10">
      <div className="mb-8 flex flex-col gap-2">
        <h1 className="text-3xl font-bold tracking-tight text-stone-900">
          What can you eat near your station?
        </h1>
        <p className="text-stone-600">
          Describe what you want in plain English. You&apos;ll get to check the filters before
          we search.
        </p>
      </div>

      {step === "typing" && (
        <form
          onSubmit={handleParse}
          className="flex max-w-3xl flex-col gap-2 rounded-2xl border border-stone-200 bg-white p-2 shadow-sm sm:flex-row"
        >
          <input
            type="text"
            required
            aria-label="What are you looking for?"
            placeholder="vegan lunch under $10 near Union Square"
            value={queryText}
            onChange={(e) => setQueryText(e.target.value)}
            className="flex-1 rounded-xl px-3 py-2.5 text-base outline-none placeholder:text-stone-400"
          />
          <button type="submit" disabled={loading || locating} className="btn-primary">
            {loading ? "Thinking..." : "Search"}
          </button>
        </form>
      )}

      {step === "typing" && (
        <div className="mt-3 flex max-w-3xl items-center gap-3 text-sm text-stone-500">
          <span>or</span>
          <button
            type="button"
            onClick={handleUseLocation}
            disabled={locating || loading}
            className="btn-chip px-4! py-2! text-sm!"
          >
            <span aria-hidden="true">📍</span>
            {locating ? "Finding your nearest station..." : "Use my location"}
          </button>
        </div>
      )}

      {step === "typing" && error && (
        <div className="mt-4 max-w-3xl rounded-xl border border-red-200 bg-red-50 p-4 text-sm">
          <p className="text-red-700">{error}</p>
          <button
            type="button"
            onClick={handleSkipToManualFilters}
            className="mt-2 font-medium text-stone-700 underline underline-offset-2 hover:text-stone-900"
          >
            Search without the AI assistant instead
          </button>
        </div>
      )}

      {step === "reviewing" && filters && (
        <form onSubmit={handleSearch} className="card flex max-w-3xl flex-col gap-5 p-6">
          <p className="text-sm text-stone-600">
            {filtersFromAi ? (
              <>
                Here&apos;s what we understood from{" "}
                <span className="font-medium text-stone-900">&ldquo;{queryText}&rdquo;</span>{" "}
                &mdash; adjust anything before we search.
              </>
            ) : (
              "Enter a subway station and any filters, then search."
            )}
          </p>
          <label className="field-label">
            Subway station
            <input
              type="text"
              required
              value={filters.station_query ?? ""}
              onChange={(e) => setFilters({ ...filters, station_query: e.target.value })}
              className="input"
            />
          </label>
          <div className="grid gap-5 sm:grid-cols-3">
            <label className="field-label">
              Max price (dollars, optional)
              <input
                type="number"
                min="0"
                step="0.5"
                value={maxPriceDollars}
                onChange={(e) => setMaxPriceDollars(e.target.value)}
                className="input"
              />
            </label>
            <label className="field-label">
              Cuisine (optional)
              <input
                type="text"
                value={filters.cuisine ?? ""}
                onChange={(e) => setFilters({ ...filters, cuisine: e.target.value || null })}
                className="input"
              />
            </label>
            <label className="field-label">
              Dietary tags, comma-separated (optional)
              <input
                type="text"
                value={dietaryTagsText}
                onChange={(e) => setDietaryTagsText(e.target.value)}
                className="input"
              />
            </label>
          </div>
          <div className="flex flex-wrap gap-x-6 gap-y-2 text-sm text-stone-700">
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={openNow}
                onChange={(e) => setOpenNow(e.target.checked)}
                className="h-4 w-4 accent-brand-600"
              />
              Open now
            </label>
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={Boolean(filters.open_late)}
                onChange={(e) => setFilters({ ...filters, open_late: e.target.checked })}
                className="h-4 w-4 accent-brand-600"
              />
              Open late (until 10 PM or later today)
            </label>
          </div>
          <div className="flex gap-2">
            <button type="button" onClick={() => setStep("typing")} className="btn-secondary">
              Back
            </button>
            <button type="submit" disabled={loading} className="btn-primary">
              {loading ? "Searching..." : "Find spots"}
            </button>
          </div>
        </form>
      )}

      {error && step !== "typing" && (
        <p className="mt-4 max-w-3xl rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </p>
      )}

      {step === "results" && results && (
        <>
          {nearestStation && (
            <p className="mb-3 inline-flex items-center gap-2 rounded-xl bg-brand-50 px-3 py-2 text-sm text-brand-700">
              <span aria-hidden="true">📍</span>
              Your nearest station is{" "}
              <span className="font-semibold">{nearestStation.name}</span>
              <span className="text-brand-600">
                (~{Math.max(1, Math.round(nearestStation.distance_m / 80))}-minute walk)
              </span>
            </p>
          )}
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-stone-600">
              <span className="font-semibold text-stone-900">{results.spots.length}</span>{" "}
              {results.spots.length === 1 ? "spot" : "spots"} near{" "}
              <span className="font-semibold text-stone-900">{results.station?.name}</span>
            </p>
            <div className="flex flex-wrap gap-2">
              {(unpricedCount > 0 || onlyNeedsPrice) && (
                <button
                  type="button"
                  onClick={() => setOnlyNeedsPrice((v) => !v)}
                  aria-pressed={onlyNeedsPrice}
                  className={`btn-secondary px-4! py-2! ${
                    onlyNeedsPrice ? "border-brand-500! bg-brand-50! text-brand-700!" : ""
                  }`}
                >
                  Needs a price ({unpricedCount})
                </button>
              )}
              <button type="button" onClick={() => setStep("reviewing")} className="btn-secondary px-4! py-2!">
                Edit filters
              </button>
              <button type="button" onClick={() => setStep("typing")} className="btn-secondary px-4! py-2!">
                New search
              </button>
            </div>
          </div>
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,440px)]">
            <div>
              {(results.spots.length > 1 || openNow) && (
                <div className="mb-3 flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    aria-pressed={openNow}
                    disabled={sorting}
                    onClick={handleOpenNowToggle}
                    title="Hide spots we know are closed right now. Spots with unknown hours stay."
                    className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-sm font-medium transition ${
                      openNow
                        ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                        : "border-stone-200 bg-white text-stone-600 hover:bg-stone-100 hover:text-stone-900"
                    }`}
                  >
                    <span
                      aria-hidden="true"
                      className={`h-2 w-2 rounded-full ${openNow ? "bg-emerald-500" : "bg-stone-300"}`}
                    />
                    Open now
                  </button>
                  <span id="sort-label" className="text-sm text-stone-500">
                    Sort by
                  </span>
                  <div
                    role="radiogroup"
                    aria-labelledby="sort-label"
                    className="inline-flex rounded-xl border border-stone-200 bg-white p-1"
                  >
                    {SORT_OPTIONS.map((option) => (
                      <button
                        key={option.value}
                        type="button"
                        role="radio"
                        aria-checked={sort === option.value}
                        disabled={sorting}
                        onClick={() => handleSortChange(option.value)}
                        className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                          sort === option.value
                            ? "bg-brand-600 text-white shadow-sm"
                            : "text-stone-600 hover:bg-stone-100 hover:text-stone-900"
                        }`}
                      >
                        {option.label}
                      </button>
                    ))}
                  </div>
                  {sorting && <span className="text-sm text-stone-400">Updating...</span>}
                </div>
              )}
              {lastFilters?.open_late && (
                <p className="mb-3 text-xs text-stone-500">
                  Hiding spots we know close before 10 PM today. Spots without known hours are
                  still shown.
                </p>
              )}
              {openNow && (
                <p className="mb-3 text-xs text-stone-500">
                  Hiding spots we know are closed right now. Spots without known hours are still
                  shown.
                </p>
              )}
              {results.spots.length === 0 && (
                <p className="card p-6 text-sm text-stone-600">
                  {openNow
                    ? `Nothing we know is open near ${results.station?.name} right now. Turn off "Open now" to see everything.`
                    : `No spots matched those filters near ${results.station?.name}. Try loosening the price or cuisine.`}
                </p>
              )}
              {onlyNeedsPrice && (
                <p className="mb-3 text-sm text-stone-600">
                  These spots don&apos;t have a price yet. If you&apos;ve eaten at one, add what you
                  paid &mdash; it helps everyone budget.
                </p>
              )}
              <ol
                className={`flex flex-col gap-3 transition-opacity ${sorting ? "opacity-50" : ""}`}
                aria-busy={sorting}
              >
                {results.spots
                  .map((spot, index) => ({ spot, rank: index + 1 }))
                  .filter(
                    ({ spot }) =>
                      !onlyNeedsPrice ||
                      spot.typical_meal_price_cents == null ||
                      pricedNow.has(spot.id),
                  )
                  .map(({ spot, rank }) => (
                  <li key={spot.id}>
                    <SpotCard
                      spot={spot}
                      rank={rank}
                      reason={spot.reason}
                      signedIn={Boolean(userId)}
                      actions={
                        userId && (
                          <>
                            <FavoriteButton spotId={spot.id} userId={userId} />
                            <PriceSubmissionButton
                              spotId={spot.id}
                              userId={userId}
                              highlight={spot.typical_meal_price_cents == null}
                              onSubmitted={(cents) => handlePriceSubmitted(spot.id, cents)}
                            />
                            <ReportButton spotId={spot.id} userId={userId} />
                          </>
                        )
                      }
                    />
                  </li>
                ))}
              </ol>
              <p className="mt-4 text-sm text-stone-500">
                Missing a place you know?{" "}
                <Link href="/spots/new" className="font-semibold text-brand-600 hover:underline">
                  Add a spot
                </Link>
              </p>
            </div>
            <div className="h-[360px] lg:sticky lg:top-24 lg:h-[calc(100vh-8rem)]">
              {results.station && <SpotsMap station={results.station} spots={results.spots} />}
            </div>
          </div>
        </>
      )}
    </main>
  );
}
