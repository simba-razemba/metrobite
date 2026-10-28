"use client";

import { useEffect, useState } from "react";
import { createClient } from "@/lib/supabase/client";

type Issue = "closed" | "wrong_price" | "wrong_hours" | "wrong_address" | "other";

const ISSUE_LABELS: Record<Issue, string> = {
  closed: "Closed",
  wrong_price: "Wrong price",
  wrong_hours: "Wrong hours",
  wrong_address: "Wrong address",
  other: "Other",
};

type Props = {
  spotId: string;
  userId: string | null;
};

/** One-tap "flag a closed/wrong spot" per the proposal. Reports go straight to
 * Supabase like favorites (RLS: reporter can insert/select their own rows).
 * Resolving a report's status needs the service role (no client `update`
 * policy exists) and has no UI yet — see HANDOFF.md open issue #3. */
export function ReportButton({ spotId, userId }: Props) {
  const [reported, setReported] = useState(false);
  const [loading, setLoading] = useState(Boolean(userId));
  const [open, setOpen] = useState(false);
  const [issue, setIssue] = useState<Issue>("closed");
  const [description, setDescription] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!userId) {
      setLoading(false);
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const supabase = createClient();
        const { data } = await supabase
          .from("community_reports")
          .select("id")
          .eq("reporter_id", userId)
          .eq("spot_id", spotId)
          .maybeSingle();
        if (!cancelled) setReported(Boolean(data));
      } catch (err) {
        console.error("ReportButton status check failed:", err);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [userId, spotId]);

  async function submit() {
    if (!userId || submitting) return;
    setSubmitting(true);
    setError(null);
    const supabase = createClient();
    try {
      const { error: insertError } = await supabase.from("community_reports").insert({
        reporter_id: userId,
        spot_id: spotId,
        issue,
        description: description.trim() || null,
      });
      if (insertError) throw insertError;
      setReported(true);
      setOpen(false);
    } catch (err) {
      console.error("ReportButton submit failed:", err);
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setSubmitting(false);
    }
  }

  if (!userId) {
    return null;
  }

  if (reported) {
    return (
      <span className="shrink-0 rounded border border-gray-200 px-2 py-1 text-xs text-gray-400">
        ⚑ Reported
      </span>
    );
  }

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        disabled={loading}
        className="shrink-0 rounded border border-gray-300 px-2 py-1 text-xs hover:bg-gray-50 disabled:opacity-50"
      >
        ⚑ Report
      </button>
    );
  }

  return (
    <div className="flex w-48 flex-col gap-2 rounded border border-gray-300 p-2 text-xs">
      <label className="flex flex-col gap-1">
        Issue
        <select
          value={issue}
          onChange={(e) => setIssue(e.target.value as Issue)}
          className="rounded border border-gray-300 px-1 py-1"
        >
          {Object.entries(ISSUE_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <label className="flex flex-col gap-1">
        Details (optional)
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          rows={2}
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
          {submitting ? "Sending..." : "Submit"}
        </button>
      </div>
    </div>
  );
}
