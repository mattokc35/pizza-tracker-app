import { haversineMiles, viewportRadiusMiles } from "@/lib/mapViewport";

describe("haversineMiles", () => {
  it("computes ~69 miles for one degree of latitude", () => {
    // One degree of latitude is ~69 miles everywhere on the globe,
    // regardless of longitude — a simple, well-known sanity check for the
    // haversine formula.
    const distance = haversineMiles(40, -74, 41, -74);
    expect(distance).toBeGreaterThan(68);
    expect(distance).toBeLessThan(70);
  });

  it("is zero for identical points", () => {
    expect(haversineMiles(40.7128, -74.006, 40.7128, -74.006)).toBeCloseTo(0);
  });
});

describe("viewportRadiusMiles", () => {
  it("matches the haversine distance from center to the given corner", () => {
    const center = { lat: 40.73, lng: -74.0 };
    const corner = { lat: 40.8, lng: -73.9 };
    expect(viewportRadiusMiles(center, corner)).toBeCloseTo(
      haversineMiles(center.lat, center.lng, corner.lat, corner.lng)
    );
  });
});
