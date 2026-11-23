import type { Metadata, Viewport } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import Link from "next/link";
import "./globals.css";
import { AuthStatus } from "@/components/AuthStatus";
import { Logo } from "@/components/Logo";
import { InstallAppButton } from "@/components/InstallAppButton";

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
  applicationName: "MetroBite",
  appleWebApp: {
    capable: true,
    title: "MetroBite",
    statusBarStyle: "default",
  },
};

export const viewport: Viewport = {
  themeColor: "#ffffff",
};

const NAV_LINKS = [
  { href: "/search", label: "Search" },
  { href: "/plan", label: "Plan" },
  { href: "/favorites", label: "Favorites" },
];

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col font-sans">
        <header className="sticky top-0 z-20 border-b border-stone-200/80 bg-white/80 backdrop-blur">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-6 gap-y-2 px-4 py-3">
            <Link href="/" aria-label="MetroBite home" className="rounded-lg">
              <Logo />
            </Link>
            <nav className="flex flex-wrap items-center gap-1 sm:gap-2">
              {NAV_LINKS.map((link) => (
                <Link
                  key={link.href}
                  href={link.href}
                  className="rounded-lg px-3 py-1.5 text-sm font-medium text-stone-600 transition hover:bg-stone-100 hover:text-stone-900"
                >
                  {link.label}
                </Link>
              ))}
              <span className="mx-1 hidden h-5 w-px bg-stone-200 sm:block" />
              <AuthStatus />
            </nav>
          </div>
        </header>
        <div className="flex-1">{children}</div>
        <footer className="border-t border-stone-200 bg-white">
          <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-4 py-6 text-sm text-stone-500 sm:flex-row">
            <Logo className="scale-90" />
            <InstallAppButton />
            <div className="flex flex-col items-center gap-1 sm:items-end">
              <p>Cheap, good food near your subway stop.</p>
              <p className="text-xs text-stone-400">
                Opening hours ©{" "}
                <a
                  href="https://www.openstreetmap.org/copyright"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="underline underline-offset-2 hover:text-stone-600"
                >
                  OpenStreetMap contributors
                </a>
              </p>
            </div>
          </div>
        </footer>
      </body>
    </html>
  );
}
