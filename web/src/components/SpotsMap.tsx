"use client";

import { useEffect, useRef } from "react";
import { Map as MapLibreMap, Marker, Popup, setWorkerUrl } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import type { SearchSpot, Station } from "@/lib/api";

// MapLibre loads its tile-processing worker via `new Worker(new URL(...))`
// internally, which Turbopack doesn't resolve correctly from inside
// node_modules (it fails silently and falls back to blocking the main
// thread). Pointing it at an explicit, bundler-resolvable URL fixes it.
if (typeof window !== "undefined") {
  setWorkerUrl(new URL("maplibre-gl/dist/maplibre-gl-worker.mjs", import.meta.url).href);
}

// A free, no-API-key vector style. Good enough for development; swap for a
// Supabase-storage-hosted or MapTiler style before shipping.
const MAP_STYLE = "https://tiles.openfreemap.org/styles/liberty";

type Props = {
  station: Station;
  spots: SearchSpot[];
};

export function SpotsMap({ station, spots }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;

    const map = new MapLibreMap({
      container: containerRef.current,
      style: MAP_STYLE,
      center: [station.longitude, station.latitude],
      zoom: 15,
    });
    mapRef.current = map;

    new Marker({ color: "#1c1917" })
      .setLngLat([station.longitude, station.latitude])
      .setPopup(new Popup().setText(station.name))
      .addTo(map);

    for (const spot of spots) {
      new Marker({ color: "#e4572e" })
        .setLngLat([spot.longitude, spot.latitude])
        .setPopup(
          new Popup().setHTML(
            `<strong>${escapeHtml(spot.name)}</strong><br/>${escapeHtml(spot.reason)}`,
          ),
        )
        .addTo(map);
    }

    return () => {
      map.remove();
      mapRef.current = null;
    };
    // Re-create the map whenever the station or result set changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [station.id, spots]);

  return <div ref={containerRef} className="h-full w-full overflow-hidden rounded-2xl border border-stone-200" />;
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
