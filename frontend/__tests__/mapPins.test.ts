import { ratingBadgeColor } from "@/lib/mapPins";

describe("ratingBadgeColor", () => {
  it("shows the gray 'unrated' color for pizzerias with no ratings yet", () => {
    expect(ratingBadgeColor(null)).toBe("#6b7280");
    expect(ratingBadgeColor(undefined)).toBe("#6b7280");
  });

  it("shows green for excellent ratings", () => {
    expect(ratingBadgeColor(4.5)).toBe("#16a34a");
    expect(ratingBadgeColor(5)).toBe("#16a34a");
  });

  it("shows lime for good ratings", () => {
    expect(ratingBadgeColor(3.5)).toBe("#65a30d");
    expect(ratingBadgeColor(4.49)).toBe("#65a30d");
  });

  it("shows amber for middling ratings", () => {
    expect(ratingBadgeColor(2.5)).toBe("#f59e0b");
    expect(ratingBadgeColor(3.49)).toBe("#f59e0b");
  });

  it("shows red for poor ratings", () => {
    expect(ratingBadgeColor(0)).toBe("#dc2626");
    expect(ratingBadgeColor(2.49)).toBe("#dc2626");
  });
});
