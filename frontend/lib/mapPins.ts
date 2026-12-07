/**
 * Pure, Leaflet-independent helpers for map pin styling — kept separate
 * from components/PizzeriaMap.tsx so they can be unit tested without
 * pulling in leaflet.markercluster (a pure-ESM package Jest can't
 * transform/require without extra config).
 */

/** Beli-style color-coded circular badge: green/lime/amber/red by score,
 * gray "unrated" color for not-yet-rated pizzerias. */
export function ratingBadgeColor(average: number | null | undefined): string {
  if (average == null) return "#6b7280"; // gray-500
  if (average >= 4.5) return "#16a34a"; // green-600
  if (average >= 3.5) return "#65a30d"; // lime-600
  if (average >= 2.5) return "#f59e0b"; // amber-500
  return "#dc2626"; // red-600
}
