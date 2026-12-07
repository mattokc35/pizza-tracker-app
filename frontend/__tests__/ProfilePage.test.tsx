import { render, screen } from "@testing-library/react";

jest.mock("@/lib/api", () => ({
  getUserProfile: jest.fn(),
}));
jest.mock("next/navigation", () => ({
  notFound: jest.fn(() => {
    throw new Error("NEXT_NOT_FOUND");
  }),
}));

import { getUserProfile } from "@/lib/api";
import ProfilePage from "@/app/profile/[username]/page";

const mockGetUserProfile = getUserProfile as jest.Mock;

describe("ProfilePage", () => {
  afterEach(() => {
    // clearAllMocks (not resetAllMocks) so the next/navigation `notFound`
    // mock keeps its throwing implementation across tests.
    jest.clearAllMocks();
  });

  it("renders stats and badges for a public profile", async () => {
    mockGetUserProfile.mockResolvedValue({
      username: "top_reviewer",
      role: "user",
      created_at: "2024-01-01T00:00:00Z",
      rating_count: 12,
      pizzerias_rated_count: 6,
      badges: ["Top Reviewer", "Prolific Reviewer"],
    });

    const jsx = await ProfilePage({ params: { username: "top_reviewer" } });
    render(jsx);

    expect(screen.getByText("top_reviewer")).toBeInTheDocument();
    expect(screen.getByText("12")).toBeInTheDocument();
    expect(screen.getByText("6")).toBeInTheDocument();
    expect(screen.getByText("Top Reviewer")).toBeInTheDocument();
    expect(screen.getByText("Prolific Reviewer")).toBeInTheDocument();
  });

  it("raises a not-found for an unknown username", async () => {
    mockGetUserProfile.mockRejectedValue(
      new Error("Request to /users/ghost failed (404): Not Found")
    );

    await expect(
      ProfilePage({ params: { username: "ghost" } })
    ).rejects.toThrow("NEXT_NOT_FOUND");
  });
});
