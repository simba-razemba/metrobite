"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { cuisineEmoji, formatEstimate } from "@/components/SpotCard";
import { createClient } from "@/lib/supabase/client";
import {
  fetchMealPlanDraft,
  type MealPlanDayInput,
  type MealPlanDraft,
  type MealPlanEntry,
} from "@/lib/api";

const DAY_LABELS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

function getWeekStartDate(date = new Date()): string {
  const day = date.getDay(); // 0=Sun..6=Sat
  const diffFromMonday = day === 0 ? 6 : day - 1;
  const monday = new Date(date);
  monday.setDate(date.getDate() - diffFromMonday);
  monday.setHours(0, 0, 0, 0);
  return monday.toISOString().slice(0, 10);
}

type AuthState = "loading" | "signed_out" | "signed_in";

export default function PlanPage() {
  const [authState, setAuthState] = useState<AuthState>("loading");
  const [userId, setUserId] = useState<string | null>(null);
  const [stations, setStations] = useState<string[]>(Array(7).fill(""));
  const [weeklyBudgetDollars, setWeeklyBudgetDollars] = useState("");
  const [dietaryTagsText, setDietaryTagsText] = useState("");
  const [draft, setDraft] = useState<MealPlanDraft | null>(null);
  const [removedDays, setRemovedDays] = useState<Set<number>>(new Set());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saveState, setSaveState] = useState<"idle" | "saving" | "saved">("idle");

  useEffect(() => {
    const supabase = createClient();
    supabase.auth.getUser().then(({ data }) => {
      if (!data.user) {
        setAuthState("signed_out");
        return;
      }
      setUserId(data.user.id);
      setAuthState("signed_in");

      supabase
        .from("profiles")
        .select("weekly_budget_cents")
        .eq("id", data.user.id)
        .single()
        .then(({ data: profile }) => {
          if (profile?.weekly_budget_cents != null) {
            setWeeklyBudgetDollars(String(profile.weekly_budget_cents / 100));
          }
        });
    });
  }, []);

  async function handleDraft() {
    setError(null);
    setDraft(null);
    setRemovedDays(new Set());
    setSaveState("idle");

    const days: MealPlanDayInput[] = stations
      .map((station, day_of_week) => ({ day_of_week, station_query: station.trim() }))
      .filter((d) => d.station_query.length > 0)
      .map((d) => ({ ...d, meal_label: "Lunch" }));

    if (days.length === 0) {
      setError("Enter at least one station for a day you want a lunch plan for.");
      return;
    }

    setLoading(true);
    try {
      const weeklyBudgetCents = weeklyBudgetDollars
        ? Math.round(Number(weeklyBudgetDollars) * 100)
        : null;
      const dietaryTags = dietaryTagsText
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean);
      const result = await fetchMealPlanDraft(days, weeklyBudgetCents, dietaryTags);
      setDraft(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  function toggleRemoved(day_of_week: number) {
    setRemovedDays((prev) => {
      const next = new Set(prev);
      if (next.has(day_of_week)) {
        next.delete(day_of_week);
      } else {
        next.add(day_of_week);
      }
      return next;
    });
  }

  async function handleSave() {
    if (!draft || !userId) return;
    const entriesToSave = draft.entries.filter((e) => !removedDays.has(e.day_of_week));
    if (entriesToSave.length === 0) {
      setError("Nothing left to save -- you removed every day.");
      return;
    }

    setSaveState("saving");
    setError(null);
    const supabase = createClient();
    const weekStartDate = getWeekStartDate();

    try {
      let planId: string;
      const { data: inserted, error: insertError } = await supabase
        .from("meal_plans")
        .insert({ user_id: userId, week_start_date: weekStartDate })
        .select("id")
        .single();

      if (insertError) {
        if (insertError.code !== "23505") throw insertError; // not a uniqueness conflict
        const { data: existing, error: fetchError } = await supabase
          .from("meal_plans")
          .select("id")
          .eq("user_id", userId)
          .eq("week_start_date", weekStartDate)
          .single();
        if (fetchError || !existing) throw fetchError ?? new Error("Could not find existing plan");
        planId = existing.id;
        const { error: deleteError } = await supabase
          .from("meal_plan_entries")
          .delete()
          .eq("meal_plan_id", planId);
        if (deleteError) throw deleteError;
      } else {
        planId = inserted.id;
      }

      const { error: entriesError } = await supabase.from("meal_plan_entries").insert(
        entriesToSave.map((e) => ({
          meal_plan_id: planId,
          day_of_week: e.day_of_week,
          meal_label: e.meal_label,
          spot_id: e.spot.id,
        })),
      );
      if (entriesError) throw entriesError;

      setSaveState("saved");
    } catch (err) {
      setSaveState("idle");
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  if (authState === "loading") {
    return null;
  }

  if (authState === "signed_out") {
    return <SignInPrompt message="to build a weekly meal plan." />;
  }

  const plannedDays = stations.filter((s) => s.trim()).length;

  return (
    <main className="mx-auto max-w-4xl px-4 py-10">
      <div className="mb-8 flex flex-col gap-2">
        <h1 className="text-3xl font-bold tracking-tight text-stone-900">Your weekly lunch plan</h1>
        <p className="text-stone-600">
          Enter the subway station you&apos;ll be near for lunch on each day you want a plan for.
          Leave a day blank to skip it.
        </p>
      </div>

      <div className="card flex flex-col gap-6 p-6">
        <div className="grid gap-3 sm:grid-cols-2">
          {DAY_LABELS.map((label, day_of_week) => (
            <label
              key={day_of_week}
              className="flex items-center gap-3 rounded-xl border border-stone-200 bg-stone-50/60 p-2 pl-3 text-sm transition focus-within:border-brand-500 focus-within:bg-white"
            >
              <span aria-hidden="true" className="w-10 shrink-0 font-semibold text-stone-500">{label.slice(0, 3)}</span>
              <input
                aria-label={`${label} station`}
                type="text"
                autoComplete="off"
                placeholder="e.g. 14 St-Union Sq"
                value={stations[day_of_week]}
                onChange={(e) => {
                  const next = [...stations];
                  next[day_of_week] = e.target.value;
                  setStations(next);
                }}
                className="min-w-0 flex-1 bg-transparent px-1 py-1.5 outline-none placeholder:text-stone-400"
              />
            </label>
          ))}
        </div>

        <div className="grid gap-5 border-t border-stone-200 pt-6 sm:grid-cols-2">
          <label className="field-label">
            Weekly budget
            <div className="relative">
              <span className="pointer-events-none absolute inset-y-0 left-3.5 flex items-center text-stone-400">
                $
              </span>
              <input
                type="number"
                min="0"
                step="1"
                placeholder="dollars"
                value={weeklyBudgetDollars}
                onChange={(e) => setWeeklyBudgetDollars(e.target.value)}
                className="input pl-7"
              />
            </div>
          </label>
          <label className="field-label">
            Dietary tags
            <input
              type="text"
              placeholder="comma-separated, optional"
              value={dietaryTagsText}
              onChange={(e) => setDietaryTagsText(e.target.value)}
              className="input"
            />
          </label>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button type="button" onClick={handleDraft} disabled={loading} className="btn-primary">
            {loading ? "Drafting..." : "Draft my plan"}
          </button>
          <span className="text-sm text-stone-500">
            {plannedDays === 0
              ? "No days filled in yet"
              : `${plannedDays} ${plannedDays === 1 ? "day" : "days"} to plan`}
          </span>
        </div>
      </div>

      {error && (
        <p className="mt-4 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </p>
      )}

      {draft && (
        <section className="mt-10">
          <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="text-xl font-bold tracking-tight text-stone-900">Your draft</h2>
              <p className="text-sm text-stone-600">
                Review your plan &mdash; remove any day you don&apos;t want, then save.
              </p>
            </div>
            <PlanTotal entries={draft.entries} removedDays={removedDays} />
          </div>
          <ul className="flex flex-col gap-3">
            {draft.entries.map((entry: MealPlanEntry) => {
              const removed = removedDays.has(entry.day_of_week);
              const price = entry.spot.typical_meal_price_cents;
              const estimate = price == null ? formatEstimate(entry.spot) : null;
              return (
                <li
                  key={entry.day_of_week}
                  className={`card flex gap-4 p-4 transition ${removed ? "opacity-40" : ""}`}
                >
                  <div className="flex w-14 shrink-0 flex-col items-center gap-1">
                    <span className="text-xs font-semibold uppercase tracking-wide text-stone-400">
                      {DAY_LABELS[entry.day_of_week].slice(0, 3)}
                    </span>
                    <span
                      aria-hidden="true"
                      className="flex h-12 w-12 items-center justify-center rounded-xl bg-brand-50 text-2xl"
                    >
                      {cuisineEmoji(entry.spot.cuisine)}
                    </span>
                  </div>
                  <div className="flex min-w-0 flex-1 flex-col gap-1">
                    <div className="flex items-start justify-between gap-3">
                      <p className="font-semibold text-stone-900">
                        {DAY_LABELS[entry.day_of_week]}: {entry.spot.name}
                      </p>
                      {price != null && (
                        <span className="shrink-0 rounded-lg bg-stone-100 px-2 py-0.5 text-sm font-semibold text-stone-800">
                          ~${(price / 100).toFixed(2)}
                        </span>
                      )}
                      {estimate && (
                        <span className="shrink-0 rounded-lg bg-stone-50 px-2 py-0.5 text-sm font-medium text-stone-400">
                          {estimate}
                        </span>
                      )}
                    </div>
                    <p className="text-sm text-stone-600">{entry.reason}</p>
                    <p className="truncate text-xs text-stone-400">
                      🚇 Near {entry.station.name}
                      {entry.spot.address ? ` — ${entry.spot.address}` : ""}
                    </p>
                    {entry.source === "fallback_top_ranked" && (
                      <p className="mt-1 text-xs text-amber-700">
                        AI assistant unavailable -- picked the top-ranked spot instead.
                      </p>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => toggleRemoved(entry.day_of_week)}
                    className="btn-chip self-start"
                  >
                    {removed ? "Undo" : "Remove"}
                  </button>
                </li>
              );
            })}
            {draft.unresolved.map((u) => (
              <li
                key={u.day_of_week}
                className="rounded-2xl border border-dashed border-stone-300 p-4 text-sm text-stone-500"
              >
                <span className="font-semibold text-stone-700">{DAY_LABELS[u.day_of_week]}:</span>{" "}
                {u.error}
              </li>
            ))}
          </ul>

          <button
            type="button"
            onClick={handleSave}
            disabled={saveState === "saving" || draft.entries.length === 0}
            className="btn-primary mt-6"
          >
            {saveState === "saving"
              ? "Saving..."
              : saveState === "saved"
                ? "Saved!"
                : "Save plan"}
          </button>
        </section>
      )}
    </main>
  );
}

function PlanTotal({
  entries,
  removedDays,
}: {
  entries: MealPlanEntry[];
  removedDays: Set<number>;
}) {
  const kept = entries.filter((e) => !removedDays.has(e.day_of_week));
  const priced = kept.filter((e) => e.spot.typical_meal_price_cents != null);
  if (priced.length === 0) return null;
  const totalCents = priced.reduce((sum, e) => sum + (e.spot.typical_meal_price_cents ?? 0), 0);
  return (
    <p className="rounded-xl bg-brand-50 px-3 py-2 text-sm text-brand-700">
      Estimated total{" "}
      <span className="font-bold">~${(totalCents / 100).toFixed(2)}</span>
      {priced.length < kept.length && (
        <span className="text-brand-600"> ({kept.length - priced.length} unpriced)</span>
      )}
    </p>
  );
}

function SignInPrompt({ message }: { message: string }) {
  return (
    <main className="mx-auto max-w-md px-4 py-20">
      <div className="card flex flex-col items-center gap-3 p-8 text-center">
        <span className="text-4xl" aria-hidden="true">
          🗓️
        </span>
        <p className="text-sm text-stone-600">
          <Link href="/login" className="font-semibold text-brand-600 underline underline-offset-2">
            Sign in
          </Link>{" "}
          {message}
        </p>
      </div>
    </main>
  );
}
