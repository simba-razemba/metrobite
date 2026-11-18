"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { fetchCommunityStats, type CommunityStats } from "@/lib/api";

const fmt = new Intl.NumberFormat("en-US");

/** Live "students have shared N prices" counter with a call to help fill the gaps. */
export function CommunityPriceStats() {
  const [stats, setStats] = useState<CommunityStats | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchCommunityStats()
      .then((data) => {
        if (!cancelled) setStats(data);
      })
      .catch((err) => console.error("CommunityPriceStats load failed:", err));
    return () => {
      cancelled = true;
    };
  }, []);

  // Nothing to show until the API answers (it may be waking up).
  if (!stats) return null;

  return (
    <section className="px-4 pb-4">
      <div className="card mx-auto flex max-w-5xl flex-col gap-6 p-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-col gap-1">
          <p className="text-sm font-semibold uppercase tracking-wide text-brand-600">
            Prices by students, for students
          </p>
          <p className="text-stone-700">
            {stats.price_submissions > 0 ? (
              <>
                <span className="font-bold text-stone-900">{fmt.format(stats.price_submissions)}</span>{" "}
                {stats.price_submissions === 1 ? "price" : "prices"} shared by{" "}
                <span className="font-bold text-stone-900">{fmt.format(stats.contributors)}</span>{" "}
                {stats.contributors === 1 ? "student" : "students"} so far.
              </>
            ) : (
              <>No student prices yet &mdash; yours could be the first.</>
            )}{" "}
            <span className="font-bold text-stone-900">{fmt.format(stats.spots_without_price)}</span>{" "}
            spots still need one.
          </p>
        </div>
        <Link href="/search" className="btn-primary shrink-0">
          Help fill in prices
        </Link>
      </div>
    </section>
  );
}
