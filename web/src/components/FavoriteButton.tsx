"use client";

import { useEffect, useState } from "react";
import { createClient } from "@/lib/supabase/client";

type Props = {
  spotId: string;
  userId: string | null;
  /** Skip the initial favorited-status lookup when the caller already knows it (e.g. the favorites list page). */
  initialFavorited?: boolean;
  onChange?: (favorited: boolean) => void;
};

export function FavoriteButton({ spotId, userId, initialFavorited, onChange }: Props) {
  const [favorited, setFavorited] = useState(initialFavorited ?? false);
  const [loading, setLoading] = useState(initialFavorited === undefined && Boolean(userId));

  useEffect(() => {
    if (!userId || initialFavorited !== undefined) {
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const supabase = createClient();
        const { data } = await supabase
          .from("favorites")
          .select("spot_id")
          .eq("user_id", userId)
          .eq("spot_id", spotId)
          .maybeSingle();
        if (!cancelled) setFavorited(Boolean(data));
      } catch (err) {
        console.error("FavoriteButton status check failed:", err);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [userId, spotId, initialFavorited]);

  async function toggle() {
    if (!userId || loading) return;
    setLoading(true);
    const supabase = createClient();
    try {
      if (favorited) {
        const { error } = await supabase
          .from("favorites")
          .delete()
          .eq("user_id", userId)
          .eq("spot_id", spotId);
        if (error) throw error;
        setFavorited(false);
        onChange?.(false);
      } else {
        const { error } = await supabase
          .from("favorites")
          .insert({ user_id: userId, spot_id: spotId });
        if (error) throw error;
        setFavorited(true);
        onChange?.(true);
      }
    } catch (err) {
      console.error("FavoriteButton toggle failed:", err);
    } finally {
      setLoading(false);
    }
  }

  if (!userId) {
    return null;
  }

  return (
    <button
      type="button"
      onClick={toggle}
      disabled={loading}
      aria-pressed={favorited}
      aria-label={favorited ? "Remove from favorites" : "Save to favorites"}
      className={`btn-chip ${favorited ? "border-brand-200 bg-brand-50 text-brand-700 hover:bg-brand-100" : ""}`}
    >
      {favorited ? "★ Saved" : "☆ Save"}
    </button>
  );
}
