"use client";

import { useEffect, useRef, useState } from "react";
import { Map as MapLibreMap, Marker, setWorkerUrl } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { getCurrentPosition } from "@/lib/api";

// Same worker fix and free map style as SpotsMap.
if (typeof window !== "undefined") {
  setWorkerUrl(new URL("maplibre-gl/dist/maplibre-gl-worker.mjs", import.meta.url).href);
}
const MAP_STYLE = "https://tiles.openfreemap.org/styles/liberty";
const MIDTOWN: [number, number] = [-73.9855, 40.758];

export type PickedLocation = { latitude: number; longitude: number };

type Props = {
  value: PickedLocation | null;
  onChange: (location: PickedLocation) => void;
};

/** A map where the student taps (or drags the pin) to mark where the spot is. */
export function LocationPicker({ value, onChange }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const markerRef = useRef<Marker | null>(null);
  const onChangeRef = useRef(onChange);
  const [locating, setLocating] = useState(false);
  const [locateError, setLocateError] = useState<string | null>(null);

  useEffect(() => {
    onChangeRef.current = onChange;
  }, [onChange]);

  useEffect(() => {
    if (!containerRef.current) return;
    const map = new MapLibreMap({
      container: containerRef.current,
      style: MAP_STYLE,
      center: MIDTOWN,
      zoom: 12,
    });
    mapRef.current = map;
    map.on("click", (event) => {
      onChangeRef.current({ latitude: event.lngLat.lat, longitude: event.lngLat.lng });
    });
    return () => {
      map.remove();
      mapRef.current = null;
      markerRef.current = null;
    };
  }, []);

  // Keep the pin where the value says.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !value) return;
    const lngLat: [number, number] = [value.longitude, value.latitude];
    if (!markerRef.current) {
      const marker = new Marker({ color: "#e4572e", draggable: true }).setLngLat(lngLat).addTo(map);
      marker.on("dragend", () => {
        const { lat, lng } = marker.getLngLat();
        onChangeRef.current({ latitude: lat, longitude: lng });
      });
      markerRef.current = marker;
    } else {
      markerRef.current.setLngLat(lngLat);
    }
  }, [value]);

  async function useMyLocation() {
    setLocateError(null);
    setLocating(true);
    try {
      const position = await getCurrentPosition();
      const location = { latitude: position.coords.latitude, longitude: position.coords.longitude };
      onChange(location);
      mapRef.current?.flyTo({ center: [location.longitude, location.latitude], zoom: 17 });
    } catch (err) {
      setLocateError(err instanceof Error ? err.message : String(err));
    } finally {
      setLocating(false);
    }
  }

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <button type="button" onClick={useMyLocation} disabled={locating} className="btn-chip px-4! py-2! text-sm!">
          <span aria-hidden="true">📍</span>
          {locating ? "Finding you..." : "I'm at the spot now"}
        </button>
        <span className="text-stone-500">or tap the map where it is (drag the pin to adjust)</span>
      </div>
      {locateError && <p className="text-xs text-red-600">{locateError}</p>}
      <div
        ref={containerRef}
        data-testid="location-picker"
        className="h-72 w-full overflow-hidden rounded-2xl border border-stone-200"
      />
      <p className="text-xs text-stone-500">
        {value
          ? `Pin at ${value.latitude.toFixed(5)}, ${value.longitude.toFixed(5)}`
          : "No location yet."}
      </p>
    </div>
  );
}
