"use client";

import { useEffect, useState, type FormEvent } from "react";
import {
  fetchModerationReports,
  resolveModerationReport,
  type ModerationReport,
} from "@/lib/api";

const TOKEN_KEY = "metrobite.adminToken";

const ISSUE_LABELS: Record<ModerationReport["issue"], string> = {
  closed: "Closed",
  wrong_price: "Wrong price",
  wrong_hours: "Wrong hours",
  wrong_address: "Wrong address",
  other: "Other",
};

const STATUS_STYLES: Record<ModerationReport["spot_status"], string> = {
  flagged: "bg-amber-50 text-amber-800 ring-amber-200",
  active: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  closed: "bg-stone-100 text-stone-600 ring-stone-200",
};

const STATUS_LABELS: Record<ModerationReport["spot_status"], string> = {
  flagged: "Hidden from search (2+ closed reports)",
  active: "Showing in search",
  closed: "Marked closed",
};

type SpotGroup = { spotId: string; spotName: string; spotStatus: ModerationReport["spot_status"]; reports: ModerationReport[] };

function groupBySpot(reports: ModerationReport[]): SpotGroup[] {
  const groups = new Map<string, SpotGroup>();
  for (const report of reports) {
    const group = groups.get(report.spot_id) ?? {
      spotId: report.spot_id,
      spotName: report.spot_name,
      spotStatus: report.spot_status,
      reports: [],
    };
    group.reports.push(report);
    groups.set(report.spot_id, group);
  }
  // Hidden spots first: a closed-or-not decision is waiting on them.
  return [...groups.values()].sort(
    (a, b) => Number(b.spotStatus === "flagged") - Number(a.spotStatus === "flagged") || b.reports.length - a.reports.length,
  );
}

function readSavedToken(): string {
  try {
    return sessionStorage.getItem(TOKEN_KEY) ?? "";
  } catch {
    return "";
  }
}

/**
 * Admin page for community reports. Not linked from the site; access is the
 * API's ADMIN_TOKEN, kept only in this browser tab's session storage.
 */
export default function ModeratePage() {
  const [token, setToken] = useState("");
  const [tokenInput, setTokenInput] = useState("");
  const [reports, setReports] = useState<ModerationReport[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [busySpot, setBusySpot] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load(adminToken: string) {
    setLoading(true);
    setError(null);
    try {
      setReports(await fetchModerationReports(adminToken));
      setToken(adminToken);
      try {
        sessionStorage.setItem(TOKEN_KEY, adminToken);
      } catch {
        // Storage unavailable: you'll just be asked again next time.
      }
    } catch (err) {
      setReports(null);
      setToken("");
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  // Reuse the password from earlier in this tab.
  useEffect(() => {
    const saved = readSavedToken();
    if (!saved) return;
    const timer = setTimeout(() => void load(saved), 0);
    return () => clearTimeout(timer);
  }, []);

  function handleUnlock(event: FormEvent) {
    event.preventDefault();
    if (tokenInput.trim()) void load(tokenInput.trim());
  }

  function handleLock() {
    try {
      sessionStorage.removeItem(TOKEN_KEY);
    } catch {
      // nothing saved
    }
    setToken("");
    setTokenInput("");
    setReports(null);
  }

  /** Apply one decision to every open report for a spot. */
  async function decide(
    group: SpotGroup,
    resolution: "resolved" | "rejected",
    spotStatus: "active" | "closed" | null,
  ) {
    setBusySpot(group.spotId);
    setError(null);
    try {
      for (const report of group.reports) {
        await resolveModerationReport(token, report.id, resolution, spotStatus);
      }
      setReports((prev) => prev?.filter((r) => r.spot_id !== group.spotId) ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      void load(token); // show what actually changed
    } finally {
      setBusySpot(null);
    }
  }

  if (!token) {
    return (
      <main className="mx-auto flex max-w-md flex-col items-center px-4 py-16">
        <h1 className="text-2xl font-bold tracking-tight text-stone-900">Moderation</h1>
        <p className="mt-1 mb-8 text-center text-sm text-stone-600">
          Review spots students have reported. Enter the admin password (the API&apos;s ADMIN_TOKEN).
        </p>
        <form onSubmit={handleUnlock} className="card flex w-full flex-col gap-4 p-6">
          <label className="field-label">
            Admin password
            <input
              type="password"
              autoComplete="off"
              value={tokenInput}
              onChange={(e) => setTokenInput(e.target.value)}
              className="input"
            />
          </label>
          {error && (
            <p className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p>
          )}
          <button type="submit" disabled={loading} className="btn-primary w-full">
            {loading ? "Checking..." : "Open moderation"}
          </button>
        </form>
      </main>
    );
  }

  const groups = groupBySpot(reports ?? []);

  return (
    <main className="mx-auto max-w-3xl px-4 py-10">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-stone-900">Moderation</h1>
          <p className="text-stone-600">
            {groups.length === 0
              ? "No open reports. Nice."
              : `${reports?.length} open ${reports?.length === 1 ? "report" : "reports"} on ${groups.length} ${groups.length === 1 ? "spot" : "spots"}.`}
          </p>
        </div>
        <div className="flex gap-2">
          <button type="button" onClick={() => void load(token)} disabled={loading} className="btn-secondary px-4! py-2!">
            {loading ? "Refreshing..." : "Refresh"}
          </button>
          <button type="button" onClick={handleLock} className="btn-secondary px-4! py-2!">
            Lock
          </button>
        </div>
      </div>

      {error && (
        <p className="mb-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p>
      )}

      <ul className="flex flex-col gap-3">
        {groups.map((group) => {
          const closedReports = group.reports.filter((r) => r.issue === "closed").length;
          const busy = busySpot === group.spotId;
          return (
            <li key={group.spotId} className={`card flex flex-col gap-3 p-5 ${busy ? "opacity-50" : ""}`}>
              <div className="flex flex-wrap items-start justify-between gap-2">
                <h2 className="font-semibold text-stone-900">{group.spotName}</h2>
                <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ring-1 ring-inset ${STATUS_STYLES[group.spotStatus]}`}>
                  {STATUS_LABELS[group.spotStatus]}
                </span>
              </div>
              <ul className="flex flex-col gap-1.5 text-sm text-stone-600">
                {group.reports.map((report) => (
                  <li key={report.id} className="flex flex-wrap gap-x-2">
                    <span className="font-medium text-stone-800">{ISSUE_LABELS[report.issue]}</span>
                    {report.description && <span>&ldquo;{report.description}&rdquo;</span>}
                    <span className="text-stone-400">
                      {new Date(report.created_at).toLocaleDateString("en-US", { month: "short", day: "numeric" })}
                    </span>
                  </li>
                ))}
              </ul>
              <div className="flex flex-wrap gap-2">
                {closedReports > 0 ? (
                  <>
                    <button type="button" disabled={busy} onClick={() => decide(group, "resolved", "closed")} className="btn-primary px-4! py-2!">
                      Confirm closed
                    </button>
                    <button type="button" disabled={busy} onClick={() => decide(group, "rejected", "active")} className="btn-secondary px-4! py-2!">
                      Still open: keep listed
                    </button>
                  </>
                ) : (
                  <>
                    <button type="button" disabled={busy} onClick={() => decide(group, "resolved", null)} className="btn-primary px-4! py-2!">
                      Mark fixed
                    </button>
                    <button type="button" disabled={busy} onClick={() => decide(group, "rejected", null)} className="btn-secondary px-4! py-2!">
                      Dismiss
                    </button>
                  </>
                )}
              </div>
            </li>
          );
        })}
      </ul>
    </main>
  );
}
