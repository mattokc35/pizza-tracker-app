import { formatAverageRating } from "@/lib/format";

describe("formatAverageRating", () => {
  it("formats a numeric average to one decimal place out of 5", () => {
    expect(formatAverageRating(4.2666)).toBe("4.3 / 5");
  });

  it("returns a placeholder when there is no average yet", () => {
    expect(formatAverageRating(null)).toBe("No ratings yet");
    expect(formatAverageRating(undefined)).toBe("No ratings yet");
  });
});
