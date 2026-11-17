"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";

export function AuthStatus() {
  const router = useRouter();
  const [email, setEmail] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const supabase = createClient();

    supabase.auth
      .getUser()
      .then(({ data }) => {
        setEmail(data.user?.email ?? null);
        setLoading(false);
      })
      .catch((err) => {
        console.error("AuthStatus getUser failed:", err);
        setLoading(false);
      });

    const { data: subscription } = supabase.auth.onAuthStateChange((_event, session) => {
      setEmail(session?.user?.email ?? null);
    });

    return () => subscription.subscription.unsubscribe();
  }, []);

  async function handleSignOut() {
    const supabase = createClient();
    await supabase.auth.signOut();
    router.push("/");
    router.refresh();
  }

  if (loading) {
    return null;
  }

  if (email) {
    return (
      <div className="flex items-center gap-2 text-sm">
        <span className="hidden max-w-[12rem] truncate text-stone-500 md:inline">{email}</span>
        <button
          onClick={handleSignOut}
          className="rounded-lg border border-stone-300 px-3 py-1.5 font-medium text-stone-700 transition hover:bg-stone-50"
        >
          Sign out
        </button>
      </div>
    );
  }

  return (
    <div className="flex items-center gap-1 text-sm">
      <Link
        href="/login"
        className="rounded-lg px-3 py-1.5 font-medium text-stone-600 transition hover:bg-stone-100 hover:text-stone-900"
      >
        Sign in
      </Link>
      <Link
        href="/signup"
        className="rounded-lg bg-brand-600 px-3 py-1.5 font-semibold text-white transition hover:bg-brand-700"
      >
        Sign up
      </Link>
    </div>
  );
}
