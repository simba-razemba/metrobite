"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { createClient } from "@/lib/supabase/client";
import { LocationPicker, type PickedLocation } from "@/components/LocationPicker";

type AuthState = "loading" | "signed_out" | "signed_in";

/** Students suggest a missing spot; it goes live once a moderator approves it. */
export default function AddSpotPage() {
  const [authState, setAuthState] = useState<AuthState>("loading");
  const [userId, setUserId] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [cuisine, setCuisine] = useState("");
  const [address, setAddress] = useState("");
  const [priceDollars, setPriceDollars] = useState("");
  const [notes, setNotes] = useState("");
  const [location, setLocation] = useState<PickedLocation | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submittedName, setSubmittedName] = useState<string | null>(null);

  useEffect(() => {
    createClient()
      .auth.getUser()
      .then(({ data }) => {
        setUserId(data.user?.id ?? null);
        setAuthState(data.user ? "signed_in" : "signed_out");
      })
      .catch(() => setAuthState("signed_out"));
  }, []);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (!userId) return;
    if (!location) {
      setError("Mark where the spot is: tap the map, or use “I'm at the spot now”.");
      return;
    }
    const priceCents = priceDollars ? Math.round(Number(priceDollars) * 100) : null;
    if (priceCents != null && (Number.isNaN(priceCents) || priceCents < 0 || priceCents > 20000)) {
      setError("Enter a typical meal price between $0 and $200, or leave it blank.");
      return;
    }

    setSubmitting(true);
    const { error: insertError } = await createClient().from("spot_submissions").insert({
      submitter_id: userId,
      name: name.trim(),
      cuisine: cuisine.trim() || null,
      address: address.trim(),
      latitude: location.latitude,
      longitude: location.longitude,
      typical_meal_price_cents: priceCents,
      notes: notes.trim() || null,
    });
    setSubmitting(false);
    if (insertError) {
      setError(
        insertError.message.includes("check constraint")
          ? "Something looks off: check the name and address, and that the pin is in New York City."
          : insertError.message,
      );
      return;
    }
    setSubmittedName(name.trim());
  }

  function reset() {
    setName("");
    setCuisine("");
    setAddress("");
    setPriceDollars("");
    setNotes("");
    setLocation(null);
    setSubmittedName(null);
  }

  if (authState === "loading") return null;

  if (authState === "signed_out") {
    return (
      <main className="mx-auto max-w-md px-4 py-20">
        <div className="card flex flex-col items-center gap-3 p-8 text-center">
          <span className="text-4xl" aria-hidden="true">
            🏪
          </span>
          <p className="text-sm text-stone-600">
            <Link href="/login" className="font-semibold text-brand-600 underline underline-offset-2">
              Sign in
            </Link>{" "}
            to add a spot that&apos;s missing from MetroBite.
          </p>
        </div>
      </main>
    );
  }

  if (submittedName) {
    return (
      <main className="mx-auto max-w-md px-4 py-20">
        <div className="card flex flex-col items-center gap-3 p-8 text-center">
          <span className="text-4xl" aria-hidden="true">
            🙌
          </span>
          <h1 className="text-xl font-bold tracking-tight text-stone-900">Thanks for adding {submittedName}</h1>
          <p className="text-sm text-stone-600">
            A moderator checks every new spot before it appears in search, usually within a day.
          </p>
          <div className="mt-2 flex flex-wrap justify-center gap-2">
            <button type="button" onClick={reset} className="btn-secondary">
              Add another spot
            </button>
            <Link href="/search" className="btn-primary">
              Back to search
            </Link>
          </div>
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-2xl px-4 py-10">
      <div className="mb-8 flex flex-col gap-2">
        <h1 className="text-3xl font-bold tracking-tight text-stone-900">Add a spot</h1>
        <p className="text-stone-600">
          Know a cheap, good place that isn&apos;t on MetroBite? Add it here. A moderator checks it
          before it shows up in search.
        </p>
      </div>
      <form onSubmit={handleSubmit} className="card flex flex-col gap-5 p-6">
        <label className="field-label">
          Name of the spot
          <input type="text" required minLength={2} maxLength={120} value={name}
                 onChange={(e) => setName(e.target.value)} className="input" />
        </label>
        <div className="grid gap-5 sm:grid-cols-2">
          <label className="field-label">
            Kind of food (optional)
            <input type="text" maxLength={60} placeholder="e.g. Pizza, Halal cart, Tacos" value={cuisine}
                   onChange={(e) => setCuisine(e.target.value)} className="input" />
          </label>
          <label className="field-label">
            Typical meal price in dollars (optional)
            <input type="number" min="0" max="200" step="0.01" value={priceDollars}
                   onChange={(e) => setPriceDollars(e.target.value)} className="input" />
          </label>
        </div>
        <label className="field-label">
          Address or cross streets
          <input type="text" required minLength={3} maxLength={200} placeholder="e.g. 14th St & 3rd Ave"
                 value={address} onChange={(e) => setAddress(e.target.value)} className="input" />
        </label>
        <div className="field-label">
          Where is it?
          <LocationPicker value={location} onChange={setLocation} />
        </div>
        <label className="field-label">
          Anything else? (optional)
          <textarea rows={2} maxLength={500} placeholder="e.g. cash only, open late, student discount"
                    value={notes} onChange={(e) => setNotes(e.target.value)} className="input" />
        </label>
        {error && (
          <p className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p>
        )}
        <button type="submit" disabled={submitting} className="btn-primary self-start">
          {submitting ? "Sending..." : "Submit spot"}
        </button>
      </form>
    </main>
  );
}
