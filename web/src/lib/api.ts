const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export type SearchFilters = {
  station_query: string | null;
  max_price_cents: number | null;
  cuisine: string | null;
  dietary_tags: string[];
  /** Wants somewhere open right now. */
  open_now?: boolean;
  /** Wants somewhere open late (until 10 PM or later today). */
  open_late?: boolean;
};

export type PriceSource = "hand_checked" | "community" | "unknown";

export type SearchSpot = {
  id: string;
  name: string;
  cuisine: string | null;
  address: string | null;
  latitude: number;
  longitude: number;
  typical_meal_price_cents: number | null;
  health_grade: string | null;
  price_source?: PriceSource;
  /** Cuisine-based estimate, only present when the spot has no known price. */
  estimated_price_low_cents?: number | null;
  estimated_price_cents?: number | null;
  estimated_price_high_cents?: number | null;
  walk_minutes?: number;
  /** From the spot's opening hours in New York time; null when hours are unknown. */
  open_now?: boolean | null;
  /** e.g. "Open now · closes 10 PM", "Closed · opens tomorrow 11 AM". */
  hours_label?: string | null;
  score: number;
  reason: string;
};

export type Station = {
  id: string;
  name: string;
  latitude: number;
  longitude: number;
};

export type SearchResults = {
  station: Station | null;
  spots: SearchSpot[];
};

export type MealPlanDayInput = {
  day_of_week: number;
  meal_label: string;
  station_query: string;
};

export type MealPlanEntry = {
  day_of_week: number;
  meal_label: string;
  station: Station;
  spot: SearchSpot;
  reason: string;
  source: "ai" | "fallback_top_ranked";
};

export type MealPlanUnresolved = {
  day_of_week: number;
  meal_label: string;
  station_query: string;
  error: string;
};

export type MealPlanDraft = {
  entries: MealPlanEntry[];
  unresolved: MealPlanUnresolved[];
};

async function parseApiError(response: Response): Promise<string> {
  try {
    const body = await response.json();
    return body.detail ?? response.statusText;
  } catch {
    return response.statusText;
  }
}

export async function parseSearchQuery(query: string): Promise<SearchFilters> {
  const response = await fetch(`${API_BASE_URL}/search/parse`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query }),
  });
  if (!response.ok) {
    throw new Error(await parseApiError(response));
  }
  return response.json();
}

/** "best" = combined ranking; "distance" = closest first; "price" = cheapest first. */
export type SearchSort = "best" | "distance" | "price";

export async function fetchSearchResults(
  filters: SearchFilters,
  sort: SearchSort = "best",
  openNow = false,
): Promise<SearchResults> {
  if (!filters.station_query) {
    throw new Error("Enter a subway station to search near.");
  }

  const params = new URLSearchParams({ station_query: filters.station_query });
  if (sort !== "best") {
    params.set("sort", sort);
  }
  if (openNow) {
    params.set("open_now", "true");
  }
  if (filters.open_late) {
    params.set("open_late", "true");
  }
  if (filters.max_price_cents != null) {
    params.set("max_price_cents", String(filters.max_price_cents));
  }
  if (filters.cuisine) {
    params.set("cuisine", filters.cuisine);
  }
  for (const tag of filters.dietary_tags) {
    params.append("dietary_tags", tag);
  }

  const response = await fetch(`${API_BASE_URL}/search/results?${params.toString()}`);
  if (!response.ok) {
    throw new Error(await parseApiError(response));
  }
  return response.json();
}

export type CommunityStats = {
  price_submissions: number;
  contributors: number;
  spots_priced_by_students: number;
  spots_without_price: number;
};

export async function fetchCommunityStats(): Promise<CommunityStats> {
  const response = await fetch(`${API_BASE_URL}/stats/community`);
  if (!response.ok) {
    throw new Error(await parseApiError(response));
  }
  return response.json();
}

export type NearestStation = Station & {
  /** Straight-line distance from the student, in metres. */
  distance_m: number;
};

export async function fetchNearestStation(
  latitude: number,
  longitude: number,
): Promise<NearestStation> {
  const params = new URLSearchParams({ lat: String(latitude), lng: String(longitude) });
  const response = await fetch(`${API_BASE_URL}/stations/nearest?${params.toString()}`);
  if (!response.ok) {
    throw new Error(await parseApiError(response));
  }
  return response.json();
}

/** The browser's current position, as a promise with student-friendly errors. */
export function getCurrentPosition(): Promise<GeolocationPosition> {
  return new Promise((resolve, reject) => {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      reject(new Error("Your browser can't share your location. Type a station instead."));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      resolve,
      (err) => {
        const messages: Record<number, string> = {
          1: "Location access was blocked. Allow it in your browser settings, or type a station instead.",
          2: "Couldn't work out where you are right now. Type a station instead.",
          3: "Finding your location took too long. Try again, or type a station instead.",
        };
        reject(new Error(messages[err.code] ?? "Couldn't get your location."));
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 },
    );
  });
}

export async function fetchMealPlanDraft(
  days: MealPlanDayInput[],
  weeklyBudgetCents: number | null,
  dietaryTags: string[],
): Promise<MealPlanDraft> {
  const response = await fetch(`${API_BASE_URL}/meal-plan/draft`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      days,
      weekly_budget_cents: weeklyBudgetCents,
      dietary_tags: dietaryTags.length > 0 ? dietaryTags : null,
    }),
  });
  if (!response.ok) {
    throw new Error(await parseApiError(response));
  }
  return response.json();
}

// --- Moderation (admin only: every call needs the API's ADMIN_TOKEN) ---

export type ModerationReport = {
  id: string;
  spot_id: string;
  spot_name: string;
  spot_status: "active" | "closed" | "flagged";
  reporter_id: string;
  issue: "closed" | "wrong_price" | "wrong_hours" | "wrong_address" | "other";
  description: string | null;
  status: "open" | "resolved" | "rejected";
  created_at: string;
};

export async function fetchModerationReports(adminToken: string): Promise<ModerationReport[]> {
  const response = await fetch(`${API_BASE_URL}/moderation/reports?status=open`, {
    headers: { "X-Admin-Token": adminToken },
  });
  if (!response.ok) {
    throw new Error(
      response.status === 403 ? "That admin password isn't right." : await parseApiError(response),
    );
  }
  return response.json();
}

export async function resolveModerationReport(
  adminToken: string,
  reportId: string,
  resolution: "resolved" | "rejected",
  spotStatus: "active" | "closed" | null,
): Promise<ModerationReport> {
  const response = await fetch(`${API_BASE_URL}/moderation/reports/${reportId}/resolve`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Admin-Token": adminToken },
    body: JSON.stringify({ resolution, spot_status: spotStatus }),
  });
  if (!response.ok) {
    throw new Error(await parseApiError(response));
  }
  return response.json();
}

export type SpotSubmission = {
  id: string;
  submitter_id: string;
  name: string;
  cuisine: string | null;
  address: string;
  latitude: number;
  longitude: number;
  typical_meal_price_cents: number | null;
  notes: string | null;
  status: "pending" | "approved" | "rejected";
  created_at: string;
  nearest_station: string | null;
  nearest_station_meters: number | null;
};

export async function fetchSpotSubmissions(adminToken: string): Promise<SpotSubmission[]> {
  const response = await fetch(`${API_BASE_URL}/moderation/spot-submissions?status=pending`, {
    headers: { "X-Admin-Token": adminToken },
  });
  if (!response.ok) {
    throw new Error(
      response.status === 403 ? "That admin password isn't right." : await parseApiError(response),
    );
  }
  return response.json();
}

export async function decideSpotSubmission(
  adminToken: string,
  submissionId: string,
  decision: "approve" | "reject",
): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/moderation/spot-submissions/${submissionId}/${decision}`,
    { method: "POST", headers: { "X-Admin-Token": adminToken } },
  );
  if (!response.ok) {
    throw new Error(await parseApiError(response));
  }
}
