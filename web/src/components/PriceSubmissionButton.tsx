"use client";

import { useState } from "react";
import { createClient } from "@/lib/supabase/client";

type Props = {
  spotId: string;
  userId: string | null;
};

function today(): string {
  return new Date().toISOString().slice(0, 10);
}

/** Let a student who's visited a spot submit what they actually paid.
 * Unlike FavoriteButton/ReportButton this is never a one-time toggle --
 * prices change over time, so repeat submissions from the same student
 * are expected and each one is kept as its own row. The server-side
 * trigger (see supabase/migrations/20261101000000_price_submissions.sql)
 * recomputes food_spots.typical_meal_price_cents as the median of all
 * submissions and flips price_source to 'community' -- unless the spot
 * is already 'hand_checked', which a submission never overwrites. */
export function PriceSubmissionButton({ spotId, userId }: Props) {
  const [open, setOpen] = useState(false);
  const [priceDollars, setPriceDollars] = useState("");
  const [visitedAt, setVisitedAt] = useState(today);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [justSubmitted, setJustSubmitted] = useState(false);

  async function submit() {
    if (!userId || submitting) return;
    const priceCents = Math.round(Number(priceDollars) * 100);
    if (!priceDollars || Number.isNaN(priceCents) || priceCents < 0) {
      setError("Enter what you paid, in dollars.");
      return;
    }

    setSubmitting(true);
    setError(null);
    const supabase = createClient();
    try {
      const { error: insertError } = await supabase.from("price_submissions").insert({
        spot_id: spotId,
        user_id: userId,
        price_cents: priceCents,
        visited_at: visitedAt,
      });
      if (insertError) throw insertError;
      setOpen(false);
      setPriceDollars("");
      setJustSubmitted(true);
      setTimeout(() => setJustSubmitted(false), 3000);
    } catch (err) {
      console.error("PriceSubmissionButton submit failed:", err);
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setSubmitting(false);
    }
  }

  if (!userId) {
    return null;
  }

  if (justSubmitted) {
    return (
      <span className="shrink-0 rounded border border-green-200 px-2 py-1 text-xs text-green-700">
        ✓ Price added
      </span>
    );
  }

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="shrink-0 rounded border border-gray-300 px-2 py-1 text-xs hover:bg-gray-50"
      >
        💲 Add price
      </button>
    );
  }

  return (
    <div className="flex w-48 flex-col gap-2 rounded border border-gray-300 p-2 text-xs">
      <label className="flex flex-col gap-1">
        What did you pay? (dollars)
        <input
          type="number"
          min="0"
          step="0.01"
          autoFocus
          value={priceDollars}
          onChange={(e) => setPriceDollars(e.target.value)}
          className="rounded border border-gray-300 px-1 py-1"
        />
      </label>
      <label className="flex flex-col gap-1">
        When
        <input
          type="date"
          value={visitedAt}
          max={today()}
          onChange={(e) => setVisitedAt(e.target.value)}
          className="rounded border border-gray-300 px-1 py-1"
        />
      </label>
      {error && <p className="text-red-600">{error}</p>}
      <div className="flex gap-2">
        <button
          type="button"
          onClick={() => setOpen(false)}
          className="rounded border border-gray-300 px-2 py-1"
        >
          Cancel
        </button>
        <button
          type="button"
          onClick={submit}
          disabled={submitting}
          className="rounded bg-black px-2 py-1 text-white disabled:opacity-50"
        >
          {submitting ? "Saving..." : "Submit"}
        </button>
      </div>
    </div>
  );
}
