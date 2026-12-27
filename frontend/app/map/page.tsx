"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import type { MapViewport, PizzeriaMapHandle } from "@/components/PizzeriaMap";
import { NearMeButton, type Coordinates } from "@/components/NearMeButton";
import { listPizzerias, listPizzeriasNear, type Pizzeria } from "@/lib/api";
import { formatAverageRating, formatDistance } from "@/lib/format";

// The Google Maps JS SDK is loaded dynamically by @vis.gl/react-google-maps
// and touches `window`/the DOM as soon as it mounts, so it must never render
// during SSR/static generation.
const PizzeriaMap = dynamic(() => import("@/components/PizzeriaMap"), {
  ssr: false,
  loading: () => (
    <div className="h-[500px] w-full rounded border bg-gray-100 flex items-center justify-center text-sm text-gray-500">
      Loading map…
    </div>
  ),
});

const NEAR_ME_RADIUS_MILES = 3;

// Above this radius (i.e. zoomed out past roughly a metro-area view), don't
// auto-fetch on every pan/zoom — a 1000+ mile radius query is both
// expensive and not useful ("see what's nearby" stops meaning anything at
// that scale). The existing viewport-radius-100-result list is left as-is
// and a hint is shown instead.
const MAX_AUTO_FETCH_RADIUS_MILES = 50;

type ViewMode = "all" | "near_me" | "viewport" | "zoomed_out";

export default function MapPage() {
  const [pizzerias, setPizzerias] = useState<Pizzeria[]>([]);
  const [userLocation, setUserLocation] = useState<Coordinates | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<ViewMode>("all");
  // Total matches for the current viewport query, vs. the (capped-at-100)
  // `pizzerias.length` actually shown — used to tell the user there's more
  // to see if they zoom in.
  const [viewportTotal, setViewportTotal] = useState<number | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const mapRef = useRef<PizzeriaMapHandle | null>(null);
  const listItemRefs = useRef<Map<string, HTMLLIElement>>(new Map());
  const hasAutoLocatedRef = useRef(false);

  useEffect(() => {
    listPizzerias(1, 100)
      .then((result) => setPizzerias(result.items))
      .catch(() => setLoadError("Could not reach the backend API."));
  }, []);

  // Auto-center on the user's location (and auto-run Near Me) as soon as the
  // page loads, so they don't have to click the button every time just to
  // see what's nearby. Silently keeps the default nationwide view if
  // geolocation is unsupported, denied, or fails — the manual "Near Me"
  // button is still there if they want to retry.
  useEffect(() => {
    if (hasAutoLocatedRef.current) return;
    hasAutoLocatedRef.current = true;

    if (typeof navigator === "undefined" || !navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(
      (position) => {
        handleNearMe({
          lat: position.coords.latitude,
          lng: position.coords.longitude,
        });
      },
      () => {
        // Silent fallback: keep whatever pizzerias/default center we already have.
      },
      { enableHighAccuracy: true, timeout: 10_000 }
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleNearMe(coords: Coordinates) {
    setUserLocation(coords);
    setViewMode("near_me");
    try {
      const result = await listPizzeriasNear(
        coords.lat,
        coords.lng,
        NEAR_ME_RADIUS_MILES
      );
      setPizzerias(result.items);
      setViewportTotal(result.total);
      setLoadError(null);
    } catch {
      setLoadError("Could not load nearby pizzerias.");
    }
  }

  // Map panned/zoomed (debounced inside PizzeriaMap): refetch pizzerias for
  // whatever area is now visible, unless zoomed out too far to be useful.
  async function handleViewportChange({ center, radiusMiles }: MapViewport) {
    if (radiusMiles > MAX_AUTO_FETCH_RADIUS_MILES) {
      setViewMode("zoomed_out");
      return;
    }
    try {
      const result = await listPizzeriasNear(
        center.lat,
        center.lng,
        radiusMiles,
        1,
        100
      );
      setPizzerias(result.items);
      setViewportTotal(result.total);
      setViewMode("viewport");
      setLoadError(null);
    } catch {
      setLoadError("Could not load pizzerias for this area.");
    }
  }

  // Pin clicked on the map: highlight + scroll to the matching list item.
  function handleSelectOnMap(id: string) {
    setSelectedId(id);
    listItemRefs.current.get(id)?.scrollIntoView({
      behavior: "smooth",
      block: "nearest",
    });
  }

  // List item clicked: highlight it and pan the map to/open its pin's popup.
  function handleSelectFromList(id: string) {
    setSelectedId(id);
    mapRef.current?.focusPizzeria(id);
  }

  const hasMoreThanShown =
    viewportTotal != null && viewportTotal > pizzerias.length;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <h1 className="text-2xl font-semibold">Map</h1>
        <NearMeButton onLocated={handleNearMe} />
      </div>

      {loadError && <p className="text-red-600 text-sm">{loadError}</p>}

      {viewMode === "zoomed_out" && (
        <p className="text-sm text-gray-500">
          Zoom in to see pizzerias in this area.
        </p>
      )}

      {viewMode === "near_me" && (
        <p className="text-sm text-gray-500">
          Showing pizzerias within {NEAR_ME_RADIUS_MILES} miles of your
          location, nearest first
          {hasMoreThanShown && " (showing the closest 100 — zoom in to see more)"}
          .
        </p>
      )}

      {viewMode === "viewport" && (
        <p className="text-sm text-gray-500">
          Showing pizzerias in the current map view
          {hasMoreThanShown
            ? ` (closest 100 of ${viewportTotal} — zoom in to see more)`
            : ""}
          .
        </p>
      )}

      <PizzeriaMap
        ref={mapRef}
        pizzerias={pizzerias}
        userLocation={userLocation}
        selectedId={selectedId}
        onSelectPizzeria={handleSelectOnMap}
        onViewportChange={handleViewportChange}
      />

      <ul className="space-y-2">
        {pizzerias.map((p) => (
          <li
            key={p.id}
            ref={(el) => {
              if (el) listItemRefs.current.set(p.id, el);
              else listItemRefs.current.delete(p.id);
            }}
            className={`border rounded p-3 bg-white cursor-pointer transition-colors ${
              selectedId === p.id ? "border-blue-500 ring-2 ring-blue-200" : ""
            }`}
            onClick={() => handleSelectFromList(p.id)}
          >
            <Link
              href={`/pizzerias/${p.id}`}
              className="font-medium text-blue-700 hover:underline"
              onClick={(e) => e.stopPropagation()}
            >
              {p.name}
            </Link>
            {p.address && <p className="text-sm text-gray-500">{p.address}</p>}
            <p className="text-sm text-gray-500">
              {formatAverageRating(p.average_rating)}
            </p>
            {p.distance_miles != null && (
              <p className="text-sm text-gray-400">
                {formatDistance(p.distance_miles)}
              </p>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
