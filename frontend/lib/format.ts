/** Pure formatting helper, tested in __tests__/format.test.ts */
export function formatAverageRating(average: number | null | undefined): string {
  if (average === null || average === undefined) {
    return "No ratings yet";
  }
  return `${average.toFixed(1)} / 5`;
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
