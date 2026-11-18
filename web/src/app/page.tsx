"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { CommunityPriceStats } from "@/components/CommunityPriceStats";

const EXAMPLE_QUERIES = [
  "vegan lunch under $10 near Union Square",
  "cheap pizza by 34 St-Penn Station",
  "halal dinner near Times Sq",
];

const STEPS = [
  {
    icon: "🚇",
    label: "Pick a station",
    body: "Tell us where you are, or where you're headed.",
  },
  {
    icon: "💵",
    label: "Set a budget",
    body: "Per meal, or for the whole week.",
  },
  {
    icon: "🥡",
    label: "Eat for less",
    body: "Get ranked, real, walkable options — no guesswork.",
  },
];

const FEATURES = [
  {
    title: "Search in plain English",
    body: "Type what you're after — \"vegan lunch under $10 near Union Square\" — and MetroBite proposes filters for you to review, then ranks real nearby spots by distance, price, and health grade.",
  },
  {
    title: "A weekly budget meal plan",
    body: "Give it a station for each day and a weekly budget, and it drafts a plan from real spots near each stop — never an invented restaurant.",
  },
  {
    title: "Built by students, for students",
    body: "Save favorites, flag a spot that's closed or wrong, and submit what you actually paid to help keep prices honest for everyone.",
  },
];

const STATS = [
  { value: "10,500+", label: "food spots" },
  { value: "Manhattan", label: "subway stations" },
  { value: "Free", label: "to search" },
];

export default function Home() {
  const router = useRouter();
  const [query, setQuery] = useState("");

  function goToSearch(text: string) {
    const trimmed = text.trim();
    router.push(trimmed ? `/search?q=${encodeURIComponent(trimmed)}` : "/search");
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    goToSearch(query);
  }

  return (
    <main className="flex flex-1 flex-col">
      <section className="relative overflow-hidden border-b border-stone-200 bg-white">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-40 left-1/2 h-[480px] w-[880px] -translate-x-1/2 rounded-full bg-brand-50 blur-3xl"
        />
        <div className="relative mx-auto flex max-w-3xl flex-col items-center gap-7 px-4 py-20 text-center sm:py-28">
          <span className="rounded-full border border-brand-200 bg-white px-3 py-1 text-xs font-semibold text-brand-700">
            For Manhattan students on a budget
          </span>
          <h1 className="text-4xl font-bold tracking-tight text-stone-900 sm:text-6xl">
            Cheap, good food
            <br className="hidden sm:block" /> near your{" "}
            <span className="text-brand-500">subway stop</span>.
          </h1>
          <p className="max-w-xl text-lg text-stone-600">
            Find a real meal you can afford, right by the station you&rsquo;re already
            standing at. No wandering, no guessing.
          </p>

          <form
            onSubmit={handleSubmit}
            className="flex w-full max-w-xl flex-col gap-2 rounded-2xl border border-stone-200 bg-white p-2 shadow-lg shadow-stone-200/60 sm:flex-row"
          >
            <label htmlFor="home-search" className="sr-only">
              What are you hungry for, and near which station?
            </label>
            <input
              id="home-search"
              type="text"
              placeholder="What are you hungry for, and where?"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="flex-1 rounded-xl px-3 py-2.5 text-base outline-none placeholder:text-stone-400"
            />
            <button type="submit" className="btn-primary">
              Find food
            </button>
          </form>

          <button
            type="button"
            onClick={() => router.push("/search?near=me")}
            className="-mt-3 inline-flex items-center gap-1.5 text-sm font-semibold text-brand-600 hover:text-brand-700 hover:underline"
          >
            <span aria-hidden="true">📍</span> Or use my location
          </button>

          <div className="flex flex-wrap justify-center gap-2">
            {EXAMPLE_QUERIES.map((example) => (
              <button
                key={example}
                type="button"
                onClick={() => goToSearch(example)}
                className="btn-chip"
              >
                {example}
              </button>
            ))}
          </div>

          <dl className="mt-4 grid w-full max-w-lg grid-cols-3 gap-4">
            {STATS.map((stat) => (
              <div key={stat.label} className="flex flex-col items-center">
                <dt className="order-2 text-xs text-stone-500">{stat.label}</dt>
                <dd className="order-1 text-lg font-bold text-stone-900">{stat.value}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      <section className="px-4 py-16">
        <div className="mx-auto max-w-5xl">
          <h2 className="text-center text-2xl font-bold tracking-tight text-stone-900">
            How it works
          </h2>
          <ol className="mt-8 grid gap-4 sm:grid-cols-3">
            {STEPS.map((step, index) => (
              <li key={step.label} className="card flex flex-col gap-3 p-6">
                <div className="flex items-center justify-between">
                  <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-50 text-2xl">
                    {step.icon}
                  </span>
                  <span className="text-sm font-semibold text-stone-300">0{index + 1}</span>
                </div>
                <p className="font-semibold text-stone-900">{step.label}</p>
                <p className="text-sm text-stone-600">{step.body}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <CommunityPriceStats />

      <section className="border-t border-stone-200 bg-white px-4 py-16">
        <div className="mx-auto grid max-w-5xl gap-10 sm:grid-cols-3">
          {FEATURES.map((feature) => (
            <div key={feature.title} className="flex flex-col gap-2">
              <span className="h-1 w-10 rounded-full bg-brand-500" />
              <h3 className="mt-2 font-semibold text-stone-900">{feature.title}</h3>
              <p className="text-sm leading-relaxed text-stone-600">{feature.body}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="px-4 py-16">
        <div className="card mx-auto flex max-w-5xl flex-col items-center gap-4 px-6 py-10 text-center">
          <h2 className="text-2xl font-bold tracking-tight text-stone-900">
            Plan a week of lunches in a minute
          </h2>
          <p className="max-w-lg text-stone-600">
            No account needed to search. Sign up to save favorites, plan your week, and
            report price changes.
          </p>
          <div className="flex flex-wrap justify-center gap-3">
            <Link href="/search" className="btn-primary">
              Find food near a station
            </Link>
            <Link href="/signup" className="btn-secondary">
              Create a free account
            </Link>
          </div>
        </div>
      </section>
    </main>
  );
}
