/**
 * Pure, Leaflet-independent helpers for map pin styling — kept separate
 * from components/PizzeriaMap.tsx so they can be unit tested without
 * pulling in leaflet.markercluster (a pure-ESM package Jest can't
 * transform/require without extra config).
 */

/** Beli-style color-coded circular badge on the 0-10 score scale:
 * green (>= 7), yellow/amber (>= 4 and < 7), red (< 4), gray "unrated"
 * color for not-yet-rated pizzerias. */
export function ratingBadgeColor(average: number | null | undefined): string {
  if (average == null) return "#6b7280"; // gray-500
  if (average >= 7) return "#16a34a"; // green-600
  if (average >= 4) return "#f59e0b"; // amber-500 (yellow)
  return "#dc2626"; // red-600
}
