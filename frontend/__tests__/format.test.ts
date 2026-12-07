import { formatAverageRating, formatDistance, formatRatingBadge } from "@/lib/format";

describe("formatAverageRating", () => {
  it("formats a numeric average to one decimal place out of 5", () => {
    expect(formatAverageRating(4.2666)).toBe("4.3 / 10");
  });

  it("returns a placeholder when there is no average yet", () => {
    expect(formatAverageRating(null)).toBe("No ratings yet");
    expect(formatAverageRating(undefined)).toBe("No ratings yet");
  });
});

describe("formatDistance", () => {
  it("formats a distance in miles to one decimal place", () => {
    expect(formatDistance(2.345)).toBe("2.3 mi away");
  });

  it("shows a 'very close' message for sub-tenth-mile distances", () => {
    expect(formatDistance(0.04)).toBe("< 0.1 mi away");
  });

  it("returns an empty string when there is no distance", () => {
    expect(formatDistance(null)).toBe("");
    expect(formatDistance(undefined)).toBe("");
  });
});

describe("formatRatingBadge", () => {
  it("formats a numeric average to one decimal place for a map pin badge", () => {
    expect(formatRatingBadge(4.2666)).toBe("4.3");
  });

  it("shows 'New' for a pizzeria with no ratings yet", () => {
    expect(formatRatingBadge(null)).toBe("New");
    expect(formatRatingBadge(undefined)).toBe("New");
  });
});
