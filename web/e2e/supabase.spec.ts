import { test, expect } from "@playwright/test";
import { createClient } from "@supabase/supabase-js";
import type { Database } from "../src/lib/supabase/database.types";

test("anon client can read public food_spots but not profiles", async () => {
  const supabase = createClient<Database>(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
  );

  const spots = await supabase.from("food_spots").select("name").limit(1);
  expect(spots.error).toBeNull();
  expect(spots.data?.length).toBe(1);

  const profiles = await supabase.from("profiles").select("*");
  expect(profiles.error).toBeNull();
  expect(profiles.data).toEqual([]);
});
