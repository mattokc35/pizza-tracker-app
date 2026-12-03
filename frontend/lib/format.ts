/** Pure formatting helper, tested in __tests__/format.test.ts */
export function formatAverageRating(average: number | null | undefined): string {
  if (average === null || average === undefined) {
    return "No ratings yet";
  }
  return `${average.toFixed(1)} / 5`;
}
