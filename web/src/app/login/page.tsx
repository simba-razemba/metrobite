"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import Link from "next/link";
import { createClient } from "@/lib/supabase/client";
import { LogoIcon } from "@/components/Logo";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);

    const supabase = createClient();
    const { error: signInError } = await supabase.auth.signInWithPassword({ email, password });

    if (signInError) {
      setError(signInError.message);
      setSubmitting(false);
      return;
    }

    router.push("/");
    router.refresh();
  }

  return (
    <main className="mx-auto flex max-w-md flex-col items-center px-4 py-16">
      <LogoIcon className="mb-4 h-12 w-12" />
      <h1 className="text-center text-2xl font-bold tracking-tight text-stone-900">Sign in</h1>
      <p className="mt-1 mb-8 text-center text-sm text-stone-600">Welcome back. Find your next cheap meal.</p>
      <form onSubmit={handleSubmit} className="card flex w-full flex-col gap-4 p-6">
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
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="input"
          />
        </label>
        <Link
          href="/forgot-password"
          className="-mt-2 self-end text-sm font-medium text-brand-600 hover:underline"
        >
          Forgot password?
        </Link>
        {error && (
          <p className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p>
        )}
        <button
          type="submit"
          disabled={submitting}
          className="btn-primary mt-2 w-full"
        >
          {submitting ? "Signing in..." : "Sign in"}
        </button>
      </form>
      <p className="mt-6 text-sm text-stone-600">
        No account yet? <Link href="/signup" className="font-semibold text-brand-600 hover:underline">Sign up</Link>
      </p>
    </main>
  );
}
