import { fireEvent, render, screen } from "@testing-library/react";

import { NearMeButton, describeGeolocationError } from "@/components/NearMeButton";

function mockGeolocation(
  impl: (
    success: PositionCallback,
    error?: PositionErrorCallback
  ) => void
) {
  Object.defineProperty(global.navigator, "geolocation", {
    value: { getCurrentPosition: impl },
    configurable: true,
  });
}

describe("describeGeolocationError", () => {
  it("returns a readable message for permission denial", () => {
    const error = {
      code: 1,
      PERMISSION_DENIED: 1,
      POSITION_UNAVAILABLE: 2,
      TIMEOUT: 3,
    } as GeolocationPositionError;
    expect(describeGeolocationError(error)).toMatch(/permission denied/i);
  });
});

describe("NearMeButton", () => {
  afterEach(() => {
    // @ts-expect-error - cleaning up the per-test mock
    delete global.navigator.geolocation;
  });

  it("calls onLocated with coordinates on success", () => {
    mockGeolocation((success) => {
      success({
        coords: { latitude: 40.7, longitude: -73.9 },
      } as GeolocationPosition);
    });
    const onLocated = jest.fn();
    render(<NearMeButton onLocated={onLocated} />);

    fireEvent.click(screen.getByRole("button", { name: /near me/i }));

    expect(onLocated).toHaveBeenCalledWith({ lat: 40.7, lng: -73.9 });
  });

  it("shows a graceful message and does not crash when permission is denied", () => {
    mockGeolocation((_success, error) => {
      error?.({
        code: 1,
        PERMISSION_DENIED: 1,
        POSITION_UNAVAILABLE: 2,
        TIMEOUT: 3,
      } as GeolocationPositionError);
    });
    const onLocated = jest.fn();
    render(<NearMeButton onLocated={onLocated} />);

    fireEvent.click(screen.getByRole("button", { name: /near me/i }));

    expect(screen.getByText(/permission denied/i)).toBeInTheDocument();
    expect(onLocated).not.toHaveBeenCalled();
  });

  it("shows a graceful message when geolocation is unsupported", () => {
    // No navigator.geolocation defined at all.
    const onLocated = jest.fn();
    render(<NearMeButton onLocated={onLocated} />);

    fireEvent.click(screen.getByRole("button", { name: /near me/i }));

    expect(screen.getByText(/not supported/i)).toBeInTheDocument();
    expect(onLocated).not.toHaveBeenCalled();
  });
});
