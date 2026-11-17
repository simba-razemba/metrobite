"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import Link from "next/link";
import { createClient } from "@/lib/supabase/client";
import { LogoIcon } from "@/components/Logo";

export default function SignUpPage() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [school, setSchool] = useState("");
  const [weeklyBudget, setWeeklyBudget] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);

    const supabase = createClient();
    const { data, error: signUpError } = await supabase.auth.signUp({ email, password });

    if (signUpError) {
      setError(signUpError.message);
      setSubmitting(false);
      return;
    }

    const userId = data.user?.id;
    if (!userId) {
      setError("Sign up succeeded but no user was returned. Try signing in.");
      setSubmitting(false);
      return;
    }

    const budgetCents = weeklyBudget ? Math.round(Number(weeklyBudget) * 100) : null;
    const { error: profileError } = await supabase.from("profiles").insert({
      id: userId,
      name,
      school: school || null,
      weekly_budget_cents: budgetCents,
    });

    if (profileError) {
      setError(`Account created, but saving your profile failed: ${profileError.message}`);
      setSubmitting(false);
      return;
    }

    router.push("/");
    router.refresh();
  }

  return (
    <main className="mx-auto flex max-w-md flex-col items-center px-4 py-16">
      <LogoIcon className="mb-4 h-12 w-12" />
      <h1 className="text-center text-2xl font-bold tracking-tight text-stone-900">Create your MetroBite account</h1>
      <p className="mt-1 mb-8 text-center text-sm text-stone-600">Free forever. Save spots, plan your week, and share prices.</p>
      <form onSubmit={handleSubmit} className="card flex w-full flex-col gap-4 p-6">
        <label className="field-label">
          Name
          <input
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="input"
          />
        </label>
        <label className="field-label">
          School (optional)
          <input
            type="text"
            value={school}
            onChange={(e) => setSchool(e.target.value)}
            className="input"
          />
        </label>
        <label className="field-label">
          Weekly food budget in dollars (optional)
          <input
            type="number"
            min="0"
            step="1"
            value={weeklyBudget}
            onChange={(e) => setWeeklyBudget(e.target.value)}
            className="input"
          />
        </label>
        <label className="field-label">
          Email
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="input"
          />
        </label>
        <label className="field-label">
          Password
          <input
            type="password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="input"
          />
        </label>
        {error && (
          <p className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p>
        )}
        <button
          type="submit"
          disabled={submitting}
          className="btn-primary mt-2 w-full"
        >
          {submitting ? "Creating account..." : "Sign up"}
        </button>
      </form>
      <p className="mt-6 text-sm text-stone-600">
        Already have an account? <Link href="/login" className="font-semibold text-brand-600 hover:underline">Sign in</Link>
      </p>
    </main>
  );
}
