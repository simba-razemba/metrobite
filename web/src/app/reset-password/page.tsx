"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { createClient } from "@/lib/supabase/client";
import { LogoIcon } from "@/components/Logo";

const MIN_PASSWORD_LENGTH = 8;

type Stage = "checking" | "ready" | "invalid" | "done";

/**
 * Where the password-reset email lands. Two kinds of link are supported:
 * - Supabase's default (?code=...), which the browser client exchanges for a
 *   session by itself -- only in the same browser that asked for the reset.
 * - ?token_hash=...&type=recovery, from a customised email template, which
 *   works on any device (e.g. asked on a laptop, opened on a phone).
 */
export default function ResetPasswordPage() {
  const router = useRouter();
  const [stage, setStage] = useState<Stage>("checking");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const supabase = createClient();
    let cancelled = false;

    (async () => {
      const query = new URLSearchParams(window.location.search);
      const hash = new URLSearchParams(window.location.hash.slice(1));
      const tokenHash = query.get("token_hash");
      const linkError = query.get("error_description") ?? hash.get("error_description");

      let ok = false;
      if (tokenHash && query.get("type") === "recovery") {
        const { error: verifyError } = await supabase.auth.verifyOtp({
          type: "recovery",
          token_hash: tokenHash,
        });
        ok = !verifyError;
      } else if (!linkError) {
        // getSession() waits for the client to finish exchanging ?code=.
        const { data } = await supabase.auth.getSession();
        ok = Boolean(data.session);
      }

      if (cancelled) return;
      // Don't leave the one-time code in the address bar or history.
      window.history.replaceState(null, "", window.location.pathname);
      setStage(ok ? "ready" : "invalid");
    })();

    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (password.length < MIN_PASSWORD_LENGTH) {
      setError(`Use at least ${MIN_PASSWORD_LENGTH} characters.`);
      return;
    }
    if (password !== confirm) {
      setError("The two passwords don't match.");
      return;
    }

    setSaving(true);
    const supabase = createClient();
    const { error: updateError } = await supabase.auth.updateUser({ password });
    setSaving(false);
    if (updateError) {
      setError(updateError.message);
      return;
    }
    setStage("done");
    router.refresh();
  }

  return (
    <main className="mx-auto flex max-w-md flex-col items-center px-4 py-16">
      <LogoIcon className="mb-4 h-12 w-12" />

      {stage === "checking" && <p className="text-sm text-stone-500">Checking your reset link...</p>}

      {stage === "invalid" && (
        <div className="card flex w-full flex-col items-center gap-3 p-8 text-center">
          <span className="text-4xl" aria-hidden="true">
            ⏳
          </span>
          <h1 className="text-xl font-bold tracking-tight text-stone-900">
            This link has expired or was already used
          </h1>
          <p className="text-sm text-stone-600">
            Reset links work once and expire after an hour. If you asked for the reset on a
            different device or browser, open the link there instead, or request a new one.
          </p>
          <Link href="/forgot-password" className="btn-primary mt-2">
            Send a new link
          </Link>
        </div>
      )}

      {stage === "ready" && (
        <>
          <h1 className="text-center text-2xl font-bold tracking-tight text-stone-900">
            Choose a new password
          </h1>
          <p className="mt-1 mb-8 text-center text-sm text-stone-600">
            You&apos;ll stay signed in after you save it.
          </p>
          <form onSubmit={handleSubmit} className="card flex w-full flex-col gap-4 p-6">
            <label className="field-label">
              New password
              <input
                type="password"
                required
                autoComplete="new-password"
                minLength={MIN_PASSWORD_LENGTH}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="input"
              />
            </label>
            <label className="field-label">
              Confirm new password
              <input
                type="password"
                required
                autoComplete="new-password"
                minLength={MIN_PASSWORD_LENGTH}
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
                className="input"
              />
            </label>
            {error && (
              <p className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                {error}
              </p>
            )}
            <button type="submit" disabled={saving} className="btn-primary mt-2 w-full">
              {saving ? "Saving..." : "Save new password"}
            </button>
          </form>
        </>
      )}

      {stage === "done" && (
        <div className="card flex w-full flex-col items-center gap-3 p-8 text-center">
          <span className="text-4xl" aria-hidden="true">
            ✅
          </span>
          <h1 className="text-xl font-bold tracking-tight text-stone-900">Password updated</h1>
          <p className="text-sm text-stone-600">You&apos;re signed in with your new password.</p>
          <Link href="/" className="btn-primary mt-2">
            Find food
          </Link>
        </div>
      )}
    </main>
  );
}
