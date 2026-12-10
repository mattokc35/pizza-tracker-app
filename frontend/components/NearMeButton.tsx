"use client";

import { useState } from "react";

export interface Coordinates {
  lat: number;
  lng: number;
}

/**
 * Human-readable message for a GeolocationPositionError. Exported mainly so
 * it can be unit-tested without needing a real browser Geolocation API.
 */
export function describeGeolocationError(error: GeolocationPositionError): string {
  switch (error.code) {
    case error.PERMISSION_DENIED:
      return "Location permission denied. Enable location access in your browser to use Near Me.";
    case error.POSITION_UNAVAILABLE:
      return "Your location is currently unavailable. Please try again.";
    case error.TIMEOUT:
      return "Timed out trying to get your location. Please try again.";
    default:
      return "Could not get your location.";
  }
}

interface NearMeButtonProps {
  onLocated: (coords: Coordinates) => void;
  disabled?: boolean;
}

/**
 * Button that requests the browser's current position via the Geolocation
 * API and reports it to the parent. Handles the "no Geolocation API"
 * environment and permission denial/other errors gracefully (no crash, a
 * readable inline message instead).
 *
 * Privacy note (Phase 7 audit): the coordinates from `onLocated` are used
 * only as transient in-memory query params for a single "near me" search
 * (see app/pizzerias and app/crud.list_pizzerias_near on the backend).
 * This component never stores, logs, or sends them anywhere besides that
 * one search request — no location history is persisted client- or
 * server-side.
 */
export function NearMeButton({ onLocated, disabled }: NearMeButtonProps) {
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  function handleClick() {
    setError(null);

    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setError("Geolocation is not supported by this browser.");
      return;
    }

    setLoading(true);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLoading(false);
        onLocated({
          lat: position.coords.latitude,
          lng: position.coords.longitude,
        });
      },
      (geoError) => {
        setLoading(false);
        setError(describeGeolocationError(geoError));
      },
      { enableHighAccuracy: true, timeout: 10_000 }
    );
  }

  return (
    <div className="space-y-1">
      <button
        type="button"
        onClick={handleClick}
        disabled={disabled || loading}
        className="bg-blue-600 text-white px-4 py-2 rounded text-sm disabled:opacity-50"
      >
        {loading ? "Locating…" : "📍 Near Me"}
      </button>
      {error && <p className="text-red-600 text-sm">{error}</p>}
    </div>
  );
}
