"use client";

import { useEffect, useState, type FormEvent } from "react";
import {
  fetchSearchResults,
  parseSearchQuery,
  type SearchFilters,
  type SearchResults,
} from "@/lib/api";
import { SpotsMap } from "@/components/SpotsMap";
import { FavoriteButton } from "@/components/FavoriteButton";
import { ReportButton } from "@/components/ReportButton";
import { PriceSubmissionButton } from "@/components/PriceSubmissionButton";
import { createClient } from "@/lib/supabase/client";

type Step = "typing" | "reviewing" | "results";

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

  useEffect(() => {
    const supabase = createClient();
    supabase.auth
      .getUser()
      .then(({ data }) => setUserId(data.user?.id ?? null))
      .catch((err) => console.error("SearchPage getUser failed:", err));
  }, []);

  async function handleParse(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const parsed = await parseSearchQuery(queryText);
      setFilters(parsed);
      setMaxPriceDollars(
        parsed.max_price_cents != null ? String(parsed.max_price_cents / 100) : "",
      );
      setDietaryTagsText(parsed.dietary_tags.join(", "));
      setFiltersFromAi(true);
      setStep("reviewing");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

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
      const data = await fetchSearchResults(confirmedFilters);
      setResults(data);
      setStep("results");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="mx-auto max-w-5xl px-4 py-8">
      <h1 className="mb-6 text-2xl font-semibold">What can you eat near your station?</h1>

      {step === "typing" && (
        <form onSubmit={handleParse} className="flex gap-2">
          <input
            type="text"
            required
            placeholder="vegan lunch under $10 near Union Square"
            value={queryText}
            onChange={(e) => setQueryText(e.target.value)}
            className="flex-1 rounded border border-gray-300 px-3 py-2"
          />
          <button
            type="submit"
            disabled={loading}
            className="rounded bg-black px-4 py-2 text-white disabled:opacity-50"
          >
            {loading ? "Thinking..." : "Search"}
          </button>
        </form>
      )}

      {step === "typing" && error && (
        <div className="mt-4 text-sm">
          <p className="text-red-600">{error}</p>
          <button
            type="button"
            onClick={handleSkipToManualFilters}
            className="mt-1 underline text-gray-600 hover:text-black"
          >
            Search without the AI assistant instead
          </button>
        </div>
      )}

      {step === "reviewing" && filters && (
        <form onSubmit={handleSearch} className="flex flex-col gap-4 rounded border border-gray-200 p-4">
          <p className="text-sm text-gray-600">
            {filtersFromAi ? (
              <>
                Here&apos;s what we understood from &ldquo;{queryText}&rdquo; &mdash; adjust
                anything before we search.
              </>
            ) : (
              "Enter a subway station and any filters, then search."
            )}
          </p>
          <label className="flex flex-col gap-1 text-sm">
            Subway station
            <input
              type="text"
              required
              value={filters.station_query ?? ""}
              onChange={(e) => setFilters({ ...filters, station_query: e.target.value })}
              className="rounded border border-gray-300 px-3 py-2"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm">
            Max price (dollars, optional)
            <input
              type="number"
              min="0"
              step="0.5"
              value={maxPriceDollars}
              onChange={(e) => setMaxPriceDollars(e.target.value)}
              className="rounded border border-gray-300 px-3 py-2"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm">
            Cuisine (optional)
            <input
              type="text"
              value={filters.cuisine ?? ""}
              onChange={(e) => setFilters({ ...filters, cuisine: e.target.value || null })}
              className="rounded border border-gray-300 px-3 py-2"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm">
            Dietary tags, comma-separated (optional)
            <input
              type="text"
              value={dietaryTagsText}
              onChange={(e) => setDietaryTagsText(e.target.value)}
              className="rounded border border-gray-300 px-3 py-2"
            />
          </label>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setStep("typing")}
              className="rounded border border-gray-300 px-4 py-2"
            >
              Back
            </button>
            <button
              type="submit"
              disabled={loading}
              className="rounded bg-black px-4 py-2 text-white disabled:opacity-50"
            >
              {loading ? "Searching..." : "Find spots"}
            </button>
          </div>
        </form>
      )}

      {error && step !== "typing" && <p className="mt-4 text-sm text-red-600">{error}</p>}

      {step === "results" && results && (
        <div className="mt-6 grid gap-6 md:grid-cols-2">
          <ol className="flex flex-col gap-3">
            {results.spots.length === 0 && (
              <p className="text-sm text-gray-600">
                No spots matched those filters near {results.station?.name}. Try loosening the
                price or cuisine.
              </p>
            )}
            {results.spots.map((spot, index) => (
              <li key={spot.id} className="rounded border border-gray-200 p-3">
                <div className="flex items-baseline justify-between gap-2">
                  <span className="font-medium">
                    {index + 1}. {spot.name}
                  </span>
                  <div className="flex items-center gap-2">
                    {spot.cuisine && (
                      <span className="text-xs text-gray-500">{spot.cuisine}</span>
                    )}
                    <FavoriteButton spotId={spot.id} userId={userId} />
                    <ReportButton spotId={spot.id} userId={userId} />
                    <PriceSubmissionButton spotId={spot.id} userId={userId} />
                  </div>
                </div>
                <p className="text-sm text-gray-600">{spot.reason}</p>
                {spot.address && <p className="text-xs text-gray-400">{spot.address}</p>}
              </li>
            ))}
          </ol>
          <div className="h-[500px]">
            {results.station && <SpotsMap station={results.station} spots={results.spots} />}
          </div>
        </div>
      )}
    </main>
  );
}
