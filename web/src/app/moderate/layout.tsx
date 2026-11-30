import type { Metadata } from "next";

// Admin-only page: keep it out of search engines.
export const metadata: Metadata = {
  title: "Moderation · MetroBite",
  robots: { index: false, follow: false },
};

export default function ModerateLayout({ children }: LayoutProps<"/moderate">) {
  return children;
}
