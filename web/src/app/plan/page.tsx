"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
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
    return (
      <main className="mx-auto max-w-2xl px-4 py-12">
        <p className="text-sm text-gray-600">
          <Link href="/login" className="underline">
            Sign in
          </Link>{" "}
          to build a weekly meal plan.
        </p>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-3xl px-4 py-8">
      <h1 className="mb-2 text-2xl font-semibold">Your weekly lunch plan</h1>
      <p className="mb-6 text-sm text-gray-600">
        Enter the subway station you&apos;ll be near for lunch on each day you want a plan for.
        Leave a day blank to skip it.
      </p>

      <div className="flex flex-col gap-3 rounded border border-gray-200 p-4">
        {DAY_LABELS.map((label, day_of_week) => (
          <label key={day_of_week} className="flex items-center gap-3 text-sm">
            <span className="w-24 shrink-0">{label}</span>
            <input
              type="text"
              autoComplete="off"
              placeholder="e.g. 14 St-Union Sq"
              value={stations[day_of_week]}
              onChange={(e) => {
                const next = [...stations];
                next[day_of_week] = e.target.value;
                setStations(next);
              }}
              className="flex-1 rounded border border-gray-300 px-3 py-1.5"
            />
          </label>
        ))}

        <label className="flex items-center gap-3 text-sm">
          <span className="w-24 shrink-0">Weekly budget</span>
          <input
            type="number"
            min="0"
            step="1"
            placeholder="dollars"
            value={weeklyBudgetDollars}
            onChange={(e) => setWeeklyBudgetDollars(e.target.value)}
            className="flex-1 rounded border border-gray-300 px-3 py-1.5"
          />
        </label>

        <label className="flex items-center gap-3 text-sm">
          <span className="w-24 shrink-0">Dietary tags</span>
          <input
            type="text"
            placeholder="comma-separated, optional"
            value={dietaryTagsText}
            onChange={(e) => setDietaryTagsText(e.target.value)}
            className="flex-1 rounded border border-gray-300 px-3 py-1.5"
          />
        </label>

        <button
          type="button"
          onClick={handleDraft}
          disabled={loading}
          className="mt-1 self-start rounded bg-black px-4 py-2 text-sm text-white disabled:opacity-50"
        >
          {loading ? "Drafting..." : "Draft my plan"}
        </button>
      </div>

      {error && <p className="mt-4 text-sm text-red-600">{error}</p>}

      {draft && (
        <div className="mt-6">
          <p className="mb-3 text-sm text-gray-600">
            Review your plan -- remove any day you don&apos;t want, then save.
          </p>
          <ul className="flex flex-col gap-3">
            {draft.entries.map((entry: MealPlanEntry) => {
              const removed = removedDays.has(entry.day_of_week);
              return (
                <li
                  key={entry.day_of_week}
                  className={`rounded border border-gray-200 p-3 ${removed ? "opacity-40" : ""}`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="font-medium">
                        {DAY_LABELS[entry.day_of_week]}: {entry.spot.name}
                      </p>
                      <p className="text-sm text-gray-600">{entry.reason}</p>
                      <p className="text-xs text-gray-400">
                        Near {entry.station.name}
                        {entry.spot.address ? ` — ${entry.spot.address}` : ""}
                      </p>
                      {entry.source === "fallback_top_ranked" && (
                        <p className="mt-1 text-xs text-amber-600">
                          AI assistant unavailable -- picked the top-ranked spot instead.
                        </p>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => toggleRemoved(entry.day_of_week)}
                      className="shrink-0 rounded border border-gray-300 px-2 py-1 text-xs hover:bg-gray-50"
                    >
                      {removed ? "Undo" : "Remove"}
                    </button>
                  </div>
                </li>
              );
            })}
            {draft.unresolved.map((u) => (
              <li
                key={u.day_of_week}
                className="rounded border border-dashed border-gray-300 p-3 text-sm text-gray-500"
              >
                {DAY_LABELS[u.day_of_week]}: {u.error}
              </li>
            ))}
          </ul>

          <button
            type="button"
            onClick={handleSave}
            disabled={saveState === "saving" || draft.entries.length === 0}
            className="mt-4 rounded bg-black px-4 py-2 text-sm text-white disabled:opacity-50"
          >
            {saveState === "saving"
              ? "Saving..."
              : saveState === "saved"
                ? "Saved!"
                : "Save plan"}
          </button>
        </div>
      )}
    </main>
  );
}
