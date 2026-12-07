"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import type { PizzeriaMapHandle } from "@/components/PizzeriaMap";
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

export default function MapPage() {
  const [pizzerias, setPizzerias] = useState<Pizzeria[]>([]);
  const [userLocation, setUserLocation] = useState<Coordinates | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [isNearMeMode, setIsNearMeMode] = useState(false);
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
    setIsNearMeMode(true);
    try {
      const result = await listPizzeriasNear(
        coords.lat,
        coords.lng,
        NEAR_ME_RADIUS_MILES
      );
      setPizzerias(result.items);
      setLoadError(null);
    } catch {
      setLoadError("Could not load nearby pizzerias.");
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

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <h1 className="text-2xl font-semibold">Map</h1>
        <NearMeButton onLocated={handleNearMe} />
      </div>

      {loadError && <p className="text-red-600 text-sm">{loadError}</p>}

      {isNearMeMode && (
        <p className="text-sm text-gray-500">
          Showing pizzerias within {NEAR_ME_RADIUS_MILES} miles of your
          location, nearest first.
        </p>
      )}

      <PizzeriaMap
        ref={mapRef}
        pizzerias={pizzerias}
        userLocation={userLocation}
        selectedId={selectedId}
        onSelectPizzeria={handleSelectOnMap}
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
