import type { MetadataRoute } from "next";

/** Makes MetroBite installable to a phone's home screen (a Progressive Web App). */
export default function manifest(): MetadataRoute.Manifest {
  return {
    id: "/",
    name: "MetroBite",
    short_name: "MetroBite",
    description: "Find cheap, good food near your subway stop.",
    start_url: "/",
    scope: "/",
    display: "standalone",
    orientation: "portrait",
    background_color: "#fafaf9",
    theme_color: "#ffffff",
    categories: ["food", "lifestyle", "travel"],
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
    shortcuts: [
      { name: "Food near me", short_name: "Near me", url: "/search?near=me" },
      { name: "Weekly plan", short_name: "Plan", url: "/plan" },
    ],
  };
}
