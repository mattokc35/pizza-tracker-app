"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useState } from "react";

import { NearMeButton, type Coordinates } from "@/components/NearMeButton";
import { listPizzerias, listPizzeriasNear, type Pizzeria } from "@/lib/api";
import { formatDistance } from "@/lib/format";

// Leaflet touches `window` on import, so the map must never render during
// SSR/static generation.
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

  useEffect(() => {
    listPizzerias(1, 100)
      .then((result) => setPizzerias(result.items))
      .catch(() => setLoadError("Could not reach the backend API."));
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

      <PizzeriaMap pizzerias={pizzerias} userLocation={userLocation} />

      <ul className="space-y-2">
        {pizzerias.map((p) => (
          <li key={p.id} className="border rounded p-3 bg-white">
            <Link
              href={`/pizzerias/${p.id}`}
              className="font-medium text-blue-700 hover:underline"
            >
              {p.name}
            </Link>
            {p.address && <p className="text-sm text-gray-500">{p.address}</p>}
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
