import Link from "next/link";
import type { ReactNode } from "react";

/** Minimal shape every spot card needs; search results and favorites both satisfy it. */
export type SpotCardSpot = {
  name: string;
  cuisine: string | null;
  address: string | null;
  typical_meal_price_cents: number | null;
  health_grade: string | null;
  price_source?: "hand_checked" | "community" | "unknown";
  estimated_price_low_cents?: number | null;
  estimated_price_high_cents?: number | null;
  open_now?: boolean | null;
  hours_label?: string | null;
};

/** "$7–$16 est." for a spot whose price is only estimated from its cuisine. */
export function formatEstimate(spot: {
  estimated_price_low_cents?: number | null;
  estimated_price_high_cents?: number | null;
}): string | null {
  const low = spot.estimated_price_low_cents;
  const high = spot.estimated_price_high_cents;
  if (low == null || high == null) return null;
  return "$" + Math.round(low / 100) + "–$" + Math.round(high / 100) + " est.";
}

type Props = {
  spot: SpotCardSpot;
  /** Shown before the name ("1. Joe's Pizza") when the list is ranked. */
  rank?: number;
  /** One-line explanation from the API, e.g. "3-minute walk, under your budget". */
  reason?: string;
  actions?: ReactNode;
  /** When false, an unpriced spot invites the visitor to sign in to add the first price. */
  signedIn?: boolean;
};

const CUISINE_EMOJI: [RegExp, string][] = [
  [/pizza/i, "🍕"],
  [/burger|hamburger/i, "🍔"],
  [/chicken/i, "🍗"],
  [/mexican|taco|tex-mex|latin/i, "🌮"],
  [/chinese|dumpling/i, "🥟"],
  [/japanese|sushi/i, "🍣"],
  [/ramen|noodle|thai|vietnamese|asian/i, "🍜"],
  [/korean|caribbean|african|soul/i, "🍲"],
  [/indian|pakistani|bangladeshi/i, "🍛"],
  [/halal|middle eastern|mediterranean|turkish|greek/i, "🥙"],
  [/bagel|bakery|pastr|donut/i, "🥯"],
  [/caf[eé]|coffee|tea/i, "☕"],
  [/sandwich|deli|hotdog/i, "🥪"],
  [/salad|vegan|vegetarian|health/i, "🥗"],
  [/ice cream|dessert|frozen/i, "🍦"],
  [/italian|pasta/i, "🍝"],
  [/seafood|fish/i, "🐟"],
  [/juice|smoothie/i, "🥤"],
];

export function cuisineEmoji(cuisine: string | null): string {
  if (!cuisine) return "🍽️";
  return CUISINE_EMOJI.find(([pattern]) => pattern.test(cuisine))?.[1] ?? "🍽️";
}

function formatPrice(cents: number | null): string | null {
  if (cents == null) return null;
  const dollars = cents / 100;
  return `~$${dollars % 1 === 0 ? dollars.toFixed(0) : dollars.toFixed(2)}`;
}

const GRADE_STYLES: Record<string, string> = {
  A: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  B: "bg-amber-50 text-amber-700 ring-amber-200",
  C: "bg-red-50 text-red-700 ring-red-200",
};

export function SpotCard({ spot, rank, reason, actions, signedIn = true }: Props) {
  const price = formatPrice(spot.typical_meal_price_cents);
  const estimate = price ? null : formatEstimate(spot);
  const grade = spot.health_grade?.toUpperCase() ?? null;

  return (
    <article className="card flex gap-4 p-4 transition hover:border-stone-300 hover:shadow-md">
      <div
        aria-hidden="true"
        className="flex h-14 w-14 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-3xl sm:h-16 sm:w-16"
      >
        {cuisineEmoji(spot.cuisine)}
      </div>
      <div className="flex min-w-0 flex-1 flex-col gap-1.5">
        <div className="flex items-start justify-between gap-3">
          <h3 className="font-semibold leading-snug text-stone-900">
            {rank != null ? `${rank}. ${spot.name}` : spot.name}
          </h3>
          {price ? (
            <span className="flex shrink-0 flex-col items-end gap-0.5">
              <span className="rounded-lg bg-stone-100 px-2 py-0.5 text-sm font-semibold text-stone-800">
                {price}
              </span>
              {spot.price_source === "community" && (
                <span className="text-[11px] text-stone-400" title="Median of prices students paid">
                  student-reported
                </span>
              )}
            </span>
          ) : estimate ? (
            <span
              className="shrink-0 rounded-lg bg-stone-50 px-2 py-0.5 text-sm font-medium text-stone-400"
              title="Estimated from similar spots. No one has reported a real price yet."
            >
              {estimate}
            </span>
          ) : (
            <span className="shrink-0 rounded-lg border border-dashed border-stone-300 px-2 py-0.5 text-xs font-medium text-stone-500">
              No price yet
            </span>
          )}
        </div>
        {(spot.cuisine || grade) && (
          <div className="flex flex-wrap items-center gap-1.5 text-xs">
            {spot.cuisine && (
              <span className="rounded-full bg-stone-100 px-2 py-0.5 font-medium text-stone-600">
                {spot.cuisine}
              </span>
            )}
            {grade && (
              <span
                className={`rounded-full px-2 py-0.5 font-semibold ring-1 ring-inset ${
                  GRADE_STYLES[grade] ?? "bg-stone-50 text-stone-600 ring-stone-200"
                }`}
                title="NYC health inspection grade"
              >
                Grade {grade}
              </span>
            )}
          </div>
        )}
        {spot.hours_label && (
          <p
            className={`flex items-center gap-1.5 text-xs font-medium ${
              spot.open_now ? "text-emerald-700" : "text-stone-500"
            }`}
          >
            <span
              aria-hidden="true"
              className={`h-2 w-2 rounded-full ${spot.open_now ? "bg-emerald-500" : "bg-stone-300"}`}
            />
            {spot.hours_label}
          </p>
        )}
        {reason && <p className="text-sm text-stone-600">{reason}</p>}
        {spot.address && <p className="truncate text-xs text-stone-400">{spot.address}</p>}
        {!price && (
          <p className="rounded-lg bg-brand-50 px-2.5 py-1.5 text-xs text-brand-700">
            <span aria-hidden="true">💡 </span>
            Know what a meal costs here? Be the first to add a price and help other students.
            {!signedIn && (
              <>
                {" "}
                <Link href="/login" className="font-semibold underline underline-offset-2">
                  Sign in to add it
                </Link>
              </>
            )}
          </p>
        )}
        {actions && <div className="mt-1 flex flex-wrap items-start gap-1.5">{actions}</div>}
      </div>
    </article>
  );
}
