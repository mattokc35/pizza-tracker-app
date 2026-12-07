/** Pure formatting helper, tested in __tests__/format.test.ts */
export function formatAverageRating(average: number | null | undefined): string {
  if (average === null || average === undefined) {
    return "No ratings yet";
  }
  return `${average.toFixed(1)} / 10`;
}

/** Short label for map pin badges, where "No ratings yet" doesn't fit.
 * Pure formatting helper, tested in __tests__/format.test.ts */
export function formatRatingBadge(average: number | null | undefined): string {
  if (average === null || average === undefined) {
    return "New";
  }
  return average.toFixed(1);
}

/** Pure formatting helper, tested in __tests__/format.test.ts */
export function formatDistance(miles: number | null | undefined): string {
  if (miles === null || miles === undefined) {
    return "";
  }
  if (miles < 0.1) {
    return "< 0.1 mi away";
  }
  return `${miles.toFixed(1)} mi away`;
}
