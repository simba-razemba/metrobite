import Link from "next/link";

const FEATURES = [
  {
    title: "Search by station + budget",
    body: "Type what you're after in plain English — \"vegan lunch under $10 near Union Square\" — and MetroBite proposes filters for you to review before anything runs, then ranks real nearby spots by distance, price, and health grade.",
  },
  {
    title: "A weekly budget meal plan",
    body: "Give it a station and a budget for each day of the week and it drafts a plan from real spots in the database — never an invented restaurant, never a place that isn't actually open near that stop.",
  },
  {
    title: "Built by students, for students",
    body: "Save favorites, flag a spot that's closed or wrong, and submit a price you actually paid — every submission helps fill in the roughly 10,000 Manhattan spots that don't have hand-checked pricing yet.",
  },
];

const STEPS = [
  { label: "1. Pick a station", body: "Tell us where you are, or where you're headed." },
  { label: "2. Set a budget", body: "Per meal, or for the whole week." },
  { label: "3. Eat for less", body: "Get ranked, real, walkable options — no guesswork." },
];

export default function Home() {
  return (
    <main className="flex flex-1 flex-col">
      <section className="border-b border-gray-200 px-4 py-16 sm:py-24">
        <div className="mx-auto flex max-w-3xl flex-col items-start gap-6">
          <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">
            Cheap, good food near your subway stop.
          </h1>
          <p className="max-w-xl text-lg text-gray-600">
            MetroBite helps Manhattan students find a real meal they can afford, right by
            the station they&rsquo;re already standing at — no more wandering, no more
            guessing what&rsquo;s nearby and what it costs.
          </p>
          <div className="flex flex-wrap gap-3">
            <Link
              href="/search"
              className="rounded bg-black px-5 py-2.5 text-sm font-medium text-white hover:bg-gray-800"
            >
              Find food near a station
            </Link>
            <Link
              href="/signup"
              className="rounded border border-gray-300 px-5 py-2.5 text-sm font-medium hover:bg-gray-50"
            >
              Create a free account
            </Link>
          </div>
          <p className="text-sm text-gray-500">
            No account needed to search — sign up to save favorites, plan your week, and
            report price changes.
          </p>
        </div>
      </section>

      <section className="border-b border-gray-200 px-4 py-14">
        <div className="mx-auto max-w-3xl">
          <h2 className="mb-8 text-sm font-semibold uppercase tracking-wide text-gray-500">
            How it works
          </h2>
          <ol className="grid gap-6 sm:grid-cols-3">
            {STEPS.map((step) => (
              <li key={step.label} className="rounded border border-gray-200 p-4">
                <p className="font-medium">{step.label}</p>
                <p className="mt-1 text-sm text-gray-600">{step.body}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="px-4 py-14">
        <div className="mx-auto max-w-3xl">
          <h2 className="mb-8 text-sm font-semibold uppercase tracking-wide text-gray-500">
            What&rsquo;s in the app
          </h2>
          <div className="grid gap-6 sm:grid-cols-3">
            {FEATURES.map((feature) => (
              <div key={feature.title} className="flex flex-col gap-2">
                <h3 className="font-medium">{feature.title}</h3>
                <p className="text-sm text-gray-600">{feature.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>
    </main>
  );
}
