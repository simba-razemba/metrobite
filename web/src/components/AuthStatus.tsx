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
      <div className="flex items-center gap-3 text-sm">
        <span className="text-gray-600">{email}</span>
        <button
          onClick={handleSignOut}
          className="rounded border border-gray-300 px-3 py-1 hover:bg-gray-50"
        >
          Sign out
        </button>
      </div>
    );
  }

  return (
    <div className="flex items-center gap-3 text-sm">
      <Link href="/login" className="hover:underline">
        Sign in
      </Link>
      <Link
        href="/signup"
        className="rounded bg-black px-3 py-1 text-white hover:bg-gray-800"
      >
        Sign up
      </Link>
    </div>
  );
}
