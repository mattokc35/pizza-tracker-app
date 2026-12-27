/**
 * Pure, map-library-independent helper for turning a map's rectangular
 * viewport into an approximate search radius — kept separate from
 * components/PizzeriaMap.tsx so it can be unit tested without pulling in
 * the Google Maps JS SDK (which needs a browser/API key to load).
 */

const EARTH_RADIUS_MILES = 3958.8;

function toRadians(deg: number): number {
  return (deg * Math.PI) / 180;
}

/** Great-circle distance between two lat/lng points, in miles (haversine
 * formula). */
export function haversineMiles(
  lat1: number,
  lng1: number,
  lat2: number,
  lng2: number
): number {
  const dLat = toRadians(lat2 - lat1);
  const dLng = toRadians(lng2 - lng1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRadians(lat1)) *
      Math.cos(toRadians(lat2)) *
      Math.sin(dLng / 2) ** 2;
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return EARTH_RADIUS_MILES * c;
}

/** Distance from a map's center to its farthest visible corner, in miles —
 * used as the radius for the existing radius-based `/pizzerias` endpoint so
 * the whole rectangular viewport is covered by the (larger, circumscribed)
 * circle, without the backend needing a separate bounding-box query. */
export function viewportRadiusMiles(
  center: { lat: number; lng: number },
  corner: { lat: number; lng: number }
): number {
  return haversineMiles(center.lat, center.lng, corner.lat, corner.lng);
}
