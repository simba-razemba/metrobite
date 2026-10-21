import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import Link from "next/link";
import "./globals.css";
import { AuthStatus } from "@/components/AuthStatus";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "MetroBite",
  description: "Find cheap, good food near your subway stop.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">
        <header className="flex items-center justify-between border-b border-gray-200 px-4 py-3">
          <Link href="/" className="text-lg font-semibold">
            MetroBite
          </Link>
          <nav className="flex items-center gap-6">
            <Link href="/search" className="text-sm hover:underline">
              Search
            </Link>
            <Link href="/plan" className="text-sm hover:underline">
              Plan
            </Link>
            <Link href="/favorites" className="text-sm hover:underline">
              Favorites
            </Link>
            <AuthStatus />
          </nav>
        </header>
        <div className="flex-1">{children}</div>
      </body>
    </html>
  );
}
