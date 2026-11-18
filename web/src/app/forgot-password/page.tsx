"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { createClient } from "@/lib/supabase/client";
import { LogoIcon } from "@/components/Logo";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sentTo, setSentTo] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);

    const supabase = createClient();
    const { error: resetError } = await supabase.auth.resetPasswordForEmail(email, {
      redirectTo: `${window.location.origin}/reset-password`,
    });
    setSubmitting(false);

    if (resetError) {
      setError(resetError.message);
      return;
    }
    // Same message whether or not an account exists, so this page can't be
    // used to find out who has signed up.
    setSentTo(email);
  }

  return (
    <main className="mx-auto flex max-w-md flex-col items-center px-4 py-16">
      <LogoIcon className="mb-4 h-12 w-12" />
      {sentTo ? (
        <div className="card flex w-full flex-col items-center gap-3 p-8 text-center">
          <span className="text-4xl" aria-hidden="true">
            📬
          </span>
          <h1 className="text-xl font-bold tracking-tight text-stone-900">Check your email</h1>
          <p className="text-sm text-stone-600">
            If there&apos;s a MetroBite account for{" "}
            <span className="font-semibold text-stone-900">{sentTo}</span>, we&apos;ve sent a link
            to reset your password. It expires in an hour.
          </p>
          <p className="text-xs text-stone-500">Can&apos;t find it? Check your spam folder.</p>
          <button
            type="button"
            onClick={() => setSentTo(null)}
            className="text-sm font-semibold text-brand-600 hover:underline"
          >
            Use a different email
          </button>
        </div>
      ) : (
        <>
          <h1 className="text-center text-2xl font-bold tracking-tight text-stone-900">
            Forgot your password?
          </h1>
          <p className="mt-1 mb-8 text-center text-sm text-stone-600">
            Enter your email and we&apos;ll send you a link to choose a new one.
          </p>
          <form onSubmit={handleSubmit} className="card flex w-full flex-col gap-4 p-6">
            <label className="field-label">
              Email
              <input
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="input"
              />
            </label>
            {error && (
              <p className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                {error}
              </p>
            )}
            <button type="submit" disabled={submitting} className="btn-primary mt-2 w-full">
              {submitting ? "Sending..." : "Send reset link"}
            </button>
          </form>
        </>
      )}
      <p className="mt-6 text-sm text-stone-600">
        Remembered it?{" "}
        <Link href="/login" className="font-semibold text-brand-600 hover:underline">
          Back to sign in
        </Link>
      </p>
    </main>
  );
}
