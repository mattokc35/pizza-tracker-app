import { render, screen } from "@testing-library/react";

import PizzeriaMap from "@/components/PizzeriaMap";

describe("PizzeriaMap", () => {
  it("shows a graceful fallback instead of crashing when no Google Maps API key is configured", () => {
    // In CI/local dev without NEXT_PUBLIC_GOOGLE_MAPS_API_KEY set (the
    // default — see .env.example), the map must not attempt to load the
    // Google Maps SDK or throw; it should render an explanatory message.
    expect(process.env.NEXT_PUBLIC_GOOGLE_MAPS_API_KEY).toBeFalsy();

    render(<PizzeriaMap pizzerias={[]} />);

    expect(screen.getByText(/map unavailable/i)).toBeInTheDocument();
    expect(screen.getByText(/NEXT_PUBLIC_GOOGLE_MAPS_API_KEY/)).toBeInTheDocument();
  });
});
