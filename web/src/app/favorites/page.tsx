"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { createClient } from "@/lib/supabase/client";
import { FavoriteButton } from "@/components/FavoriteButton";
import { ReportButton } from "@/components/ReportButton";
import { PriceSubmissionButton } from "@/components/PriceSubmissionButton";

type AuthState = "loading" | "signed_out" | "signed_in";

type FavoriteSpot = {
  id: string;
  name: string;
  cuisine: string | null;
  address: string | null;
  typical_meal_price_cents: number | null;
  health_grade: string | null;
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
          .then(({ data: rows, error: fetchError }) => {
            if (fetchError) throw fetchError;
            setSpots((rows ?? []).map((r) => r.food_spots).filter((s): s is FavoriteSpot => s != null));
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
      <main className="mx-auto max-w-2xl px-4 py-12">
        <p className="text-sm text-gray-600">
          <Link href="/login" className="underline">
            Sign in
          </Link>{" "}
          to see your saved spots.
        </p>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-2xl px-4 py-8">
      <h1 className="mb-6 text-2xl font-semibold">Your saved spots</h1>

      {error && <p className="mb-4 text-sm text-red-600">{error}</p>}

      {spots.length === 0 ? (
        <p className="text-sm text-gray-600">
          Nothing saved yet.{" "}
          <Link href="/search" className="underline">
            Search for food
          </Link>{" "}
          and tap &ldquo;Save&rdquo; on a spot to add it here.
        </p>
      ) : (
        <ul className="flex flex-col gap-3">
          {spots.map((spot) => (
            <li
              key={spot.id}
              className="flex items-start justify-between gap-3 rounded border border-gray-200 p-3"
            >
              <div>
                <p className="font-medium">{spot.name}</p>
                <p className="text-sm text-gray-600">
                  {[
                    spot.cuisine,
                    spot.typical_meal_price_cents != null
                      ? `~$${(spot.typical_meal_price_cents / 100).toFixed(2)}`
                      : null,
                    spot.health_grade ? `Grade ${spot.health_grade}` : null,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
                {spot.address && <p className="text-xs text-gray-400">{spot.address}</p>}
              </div>
              <div className="flex shrink-0 flex-col items-end gap-2">
                <FavoriteButton
                  spotId={spot.id}
                  userId={userId}
                  initialFavorited
                  onChange={(favorited) => {
                    if (!favorited) handleUnfavorited(spot.id);
                  }}
                />
                <ReportButton spotId={spot.id} userId={userId} />
                <PriceSubmissionButton spotId={spot.id} userId={userId} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
