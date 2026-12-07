import { ratingBadgeColor } from "@/lib/mapPins";

describe("ratingBadgeColor", () => {
  it("shows the gray 'unrated' color for pizzerias with no ratings yet", () => {
    expect(ratingBadgeColor(null)).toBe("#6b7280");
    expect(ratingBadgeColor(undefined)).toBe("#6b7280");
  });

  it("shows green for scores of 7 and above", () => {
    expect(ratingBadgeColor(7)).toBe("#16a34a");
    expect(ratingBadgeColor(10)).toBe("#16a34a");
  });

  it("shows yellow/amber for middling scores (4 up to just under 7)", () => {
    expect(ratingBadgeColor(4)).toBe("#f59e0b");
    expect(ratingBadgeColor(6.99)).toBe("#f59e0b");
  });

  it("shows red for scores below 4", () => {
    expect(ratingBadgeColor(0)).toBe("#dc2626");
    expect(ratingBadgeColor(3.99)).toBe("#dc2626");
  });
});
