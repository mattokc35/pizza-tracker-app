import { render, screen, waitFor } from "@testing-library/react";

import ForYouPage from "@/app/for-you/page";

jest.mock("@auth0/nextjs-auth0/client", () => ({
  useUser: jest.fn(),
}));
jest.mock("@/lib/api", () => ({
  ...jest.requireActual("@/lib/api"),
  getMe: jest.fn(),
  syncProfile: jest.fn(),
  getRecommendations: jest.fn(),
}));

import { useUser } from "@auth0/nextjs-auth0/client";
import { getMe, getRecommendations } from "@/lib/api";

const mockUseUser = useUser as jest.Mock;
const mockGetMe = getMe as jest.Mock;
const mockGetRecommendations = getRecommendations as jest.Mock;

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

describe("ForYouPage", () => {
  afterEach(() => {
    jest.resetAllMocks();
  });

  it("prompts logged-out visitors to log in", async () => {
    mockUseUser.mockReturnValue({ user: null, isLoading: false });

    render(<ForYouPage />);

    await waitFor(() =>
      expect(
        screen.getByText(/log in to see your personalized recommendations/i)
      ).toBeInTheDocument()
    );
    expect(mockGetRecommendations).not.toHaveBeenCalled();
  });

  it("shows ranked recommendations for a logged-in user", async () => {
    mockUseUser.mockReturnValue({
      user: { email: "a@example.com" },
      isLoading: false,
    });
    mockGetMe.mockResolvedValue(SAMPLE_ME);
    mockGetRecommendations.mockResolvedValue({
      items: [
        {
          id: "p1",
          name: "Tony's Pizza",
          address: "123 Main St",
          lat: 1,
          lng: 2,
          average_rating: 8.2,
          personalized_score: 9.1,
          method: "collaborative",
          attribute_score: 8.5,
          collaborative_score: 9.4,
        },
      ],
      method_summary: "collaborative",
    });

    render(<ForYouPage />);

    await waitFor(() =>
      expect(screen.getByText("Tony's Pizza")).toBeInTheDocument()
    );
    expect(screen.getByText("9.1")).toBeInTheDocument();
    expect(screen.getByText(/based on similar users/i)).toBeInTheDocument();
  });

  it("shows an empty state when there are no recommendations yet", async () => {
    mockUseUser.mockReturnValue({
      user: { email: "a@example.com" },
      isLoading: false,
    });
    mockGetMe.mockResolvedValue(SAMPLE_ME);
    mockGetRecommendations.mockResolvedValue({ items: [], method_summary: "weighted_fallback" });

    render(<ForYouPage />);

    await waitFor(() =>
      expect(screen.getByText(/no recommendations yet/i)).toBeInTheDocument()
    );
  });

  it("shows an error state when the request fails", async () => {
    mockUseUser.mockReturnValue({
      user: { email: "a@example.com" },
      isLoading: false,
    });
    mockGetMe.mockResolvedValue(SAMPLE_ME);
    mockGetRecommendations.mockRejectedValue(new Error("boom"));

    render(<ForYouPage />);

    await waitFor(() =>
      expect(screen.getByText(/couldn't load your recommendations/i)).toBeInTheDocument()
    );
  });
});
