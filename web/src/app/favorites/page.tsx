"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { createClient } from "@/lib/supabase/client";
import { FavoriteButton } from "@/components/FavoriteButton";
import { ReportButton } from "@/components/ReportButton";
import { PriceSubmissionButton } from "@/components/PriceSubmissionButton";
import { SpotCard } from "@/components/SpotCard";

type AuthState = "loading" | "signed_out" | "signed_in";

type FavoriteSpot = {
  id: string;
  name: string;
  cuisine: string | null;
  address: string | null;
  typical_meal_price_cents: number | null;
  health_grade: string | null;
  estimated_price_low_cents?: number | null;
  estimated_price_high_cents?: number | null;
};

export default function FavoritesPage() {
  const [authState, setAuthState] = useState<AuthState>("loading");
  const [userId, setUserId] = useState<string | null>(null);
  const [spots, setSpots] = useState<FavoriteSpot[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const supabase = createClient();
    supabase.auth
      .getUser()
      .then(({ data }) => {
        if (!data.user) {
          setAuthState("signed_out");
          setLoading(false);
          return;
        }
        setUserId(data.user.id);
        setAuthState("signed_in");

        return supabase
          .from("favorites")
          .select(
            "food_spots(id, name, cuisine, address, typical_meal_price_cents, health_grade)",
          )
          .eq("user_id", data.user.id)
          .order("created_at", { ascending: false })
          .then(async ({ data: rows, error: fetchError }) => {
            if (fetchError) throw fetchError;
            const favorites = (rows ?? [])
              .map((r) => r.food_spots)
              .filter((s): s is FavoriteSpot => s != null);
            // Attach cuisine estimates to unpriced favorites (the view is tiny).
            const { data: estimates } = await supabase
              .from("cuisine_price_estimates")
              .select("cuisine, low_cents, high_cents");
            const byCuisine = new Map((estimates ?? []).map((e) => [e.cuisine, e]));
            setSpots(
              favorites.map((s) => {
                const est =
                  s.typical_meal_price_cents == null && s.cuisine
                    ? byCuisine.get(s.cuisine)
                    : undefined;
                return est
                  ? {
                      ...s,
                      estimated_price_low_cents: est.low_cents,
                      estimated_price_high_cents: est.high_cents,
                    }
                  : s;
              }),
            );
          });
      })
      .catch((err) => {
        console.error("FavoritesPage load failed:", err);
        setError(err instanceof Error ? err.message : String(err));
      })
      .finally(() => setLoading(false));
  }, []);

  function handleUnfavorited(spotId: string) {
    setSpots((prev) => prev.filter((s) => s.id !== spotId));
  }

  if (authState === "loading" || loading) {
    return null;
  }

  if (authState === "signed_out") {
    return (
      <main className="mx-auto max-w-md px-4 py-20">
        <div className="card flex flex-col items-center gap-3 p-8 text-center">
          <span className="text-4xl" aria-hidden="true">
            ⭐
          </span>
          <p className="text-sm text-stone-600">
            <Link href="/login" className="font-semibold text-brand-600 underline underline-offset-2">
              Sign in
            </Link>{" "}
            to see your saved spots.
          </p>
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-3xl px-4 py-10">
      <div className="mb-8 flex flex-col gap-2">
        <h1 className="text-3xl font-bold tracking-tight text-stone-900">Your saved spots</h1>
        <p className="text-stone-600">The places you keep coming back to.</p>
      </div>

      {error && (
        <p className="mb-4 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </p>
      )}

      {spots.length === 0 ? (
        <div className="card flex flex-col items-center gap-3 p-10 text-center">
          <span className="text-4xl" aria-hidden="true">
            🍽️
          </span>
          <p className="text-sm text-stone-600">
            Nothing saved yet.{" "}
            <Link href="/search" className="font-semibold text-brand-600 underline underline-offset-2">
              Search for food
            </Link>{" "}
            and tap &ldquo;Save&rdquo; on a spot to add it here.
          </p>
        </div>
      ) : (
        <ul className="flex flex-col gap-3">
          {spots.map((spot) => (
            <li key={spot.id}>
              <SpotCard
                spot={spot}
                actions={
                  <>
                    <FavoriteButton
                      spotId={spot.id}
                      userId={userId}
                      initialFavorited
                      onChange={(favorited) => {
                        if (!favorited) handleUnfavorited(spot.id);
                      }}
                    />
                    <PriceSubmissionButton
                      spotId={spot.id}
                      userId={userId}
                      highlight={spot.typical_meal_price_cents == null}
                    />
                    <ReportButton spotId={spot.id} userId={userId} />
                  </>
                }
              />
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
