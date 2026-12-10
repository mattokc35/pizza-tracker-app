import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import PreferencesPage from "@/app/preferences/page";

jest.mock("@auth0/nextjs-auth0/client", () => ({
  useUser: jest.fn(),
}));
jest.mock("@/lib/api", () => ({
  ...jest.requireActual("@/lib/api"),
  getMe: jest.fn(),
  syncProfile: jest.fn(),
  getMyWeights: jest.fn(),
  updateMyWeights: jest.fn(),
}));

import { useUser } from "@auth0/nextjs-auth0/client";
import { getMe, getMyWeights, updateMyWeights } from "@/lib/api";

const mockUseUser = useUser as jest.Mock;
const mockGetMe = getMe as jest.Mock;
const mockGetMyWeights = getMyWeights as jest.Mock;
const mockUpdateMyWeights = updateMyWeights as jest.Mock;

const SAMPLE_WEIGHTS = {
  crust_flavor: 5,
  crust_texture: 5,
  crust_consistency: 5,
  char_bake_level: 5,
  chew_crispiness_balance: 5,
  sauce_flavor: 5,
  sauce_viscosity: 5,
  sauce_sweetness_acidity: 5,
  sauce_amount: 5,
  cheese_quality: 5,
  cheese_distribution: 5,
  cheese_grease_level: 5,
  cheese_browning: 5,
  value: 5,
  ingredient_quality: 5,
  freshness: 5,
  slice_size: 5,
  serving_temperature: 5,
  crust_topping_ratio: 5,
  reheat_quality: 5,
  speed_of_service: 5,
};

const SAMPLE_ME = {
  id: "u1",
  auth0_sub: "auth0|u1",
  username: "pizza_fan",
  name: null,
  email: "a@example.com",
  role: "user",
  created_at: "2024-01-01T00:00:00Z",
  updated_at: "2024-01-01T00:00:00Z",
};

describe("PreferencesPage", () => {
  afterEach(() => {
    jest.resetAllMocks();
  });

  it("prompts logged-out visitors to log in", async () => {
    mockUseUser.mockReturnValue({ user: null, isLoading: false });

    render(<PreferencesPage />);

    await waitFor(() =>
      expect(screen.getByText(/log in to set your taste preferences/i)).toBeInTheDocument()
    );
    expect(mockGetMyWeights).not.toHaveBeenCalled();
  });

  it("loads and saves weights for a logged-in user", async () => {
    mockUseUser.mockReturnValue({
      user: { email: "a@example.com" },
      isLoading: false,
    });
    mockGetMe.mockResolvedValue(SAMPLE_ME);
    mockGetMyWeights.mockResolvedValue(SAMPLE_WEIGHTS);
    mockUpdateMyWeights.mockResolvedValue({ ...SAMPLE_WEIGHTS, crust_flavor: 9 });

    render(<PreferencesPage />);

    await waitFor(() =>
      expect(screen.getByText("Taste preferences")).toBeInTheDocument()
    );

    const crustLabel = screen.getByText("Crust flavor").closest("label");
    const crustSlider = crustLabel!.querySelector("input[type=range]")!;
    fireEvent.change(crustSlider, { target: { value: "9" } });

    fireEvent.click(screen.getByRole("button", { name: /save preferences/i }));

    await waitFor(() =>
      expect(mockUpdateMyWeights).toHaveBeenCalledWith(
        expect.objectContaining({ crust_flavor: 9 })
      )
    );
    await waitFor(() =>
      expect(screen.getByText(/preferences saved/i)).toBeInTheDocument()
    );
  });

  it("shows an error state when loading weights fails", async () => {
    mockUseUser.mockReturnValue({
      user: { email: "a@example.com" },
      isLoading: false,
    });
    mockGetMe.mockResolvedValue(SAMPLE_ME);
    mockGetMyWeights.mockRejectedValue(new Error("boom"));

    render(<PreferencesPage />);

    await waitFor(() =>
      expect(screen.getByText(/couldn't load your preferences/i)).toBeInTheDocument()
    );
  });
});
