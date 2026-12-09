import { render, screen, waitFor, fireEvent } from "@testing-library/react";

jest.mock("@/lib/api", () => ({
  getUserProfile: jest.fn(),
  getMe: jest.fn(),
  updateMyProfile: jest.fn(),
  syncProfile: jest.fn().mockResolvedValue(undefined),
}));
jest.mock("@auth0/nextjs-auth0/client", () => ({
  useUser: jest.fn(),
}));
jest.mock("next/navigation", () => ({
  notFound: jest.fn(() => {
    throw new Error("NEXT_NOT_FOUND");
  }),
}));

import { getUserProfile, getMe, updateMyProfile } from "@/lib/api";
import { useUser } from "@auth0/nextjs-auth0/client";
import ProfilePage from "@/app/profile/[username]/page";

const mockGetUserProfile = getUserProfile as jest.Mock;
const mockGetMe = getMe as jest.Mock;
const mockUpdateMyProfile = updateMyProfile as jest.Mock;
const mockUseUser = useUser as jest.Mock;

describe("ProfilePage", () => {
  beforeEach(() => {
    // Logged-out by default; individual tests override for "own profile".
    mockUseUser.mockReturnValue({ user: null, isLoading: false });
    mockGetMe.mockResolvedValue(null);
  });

  afterEach(() => {
    // clearAllMocks (not resetAllMocks) so the next/navigation `notFound`
    // mock keeps its throwing implementation across tests.
    jest.clearAllMocks();
  });

  it("renders stats and badges for a public profile", async () => {
    mockGetUserProfile.mockResolvedValue({
      username: "top_reviewer",
      name: null,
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

  it("shows name as the heading and @username as secondary text", async () => {
    mockGetUserProfile.mockResolvedValue({
      username: "mattokc35",
      name: "Matt O",
      role: "user",
      created_at: "2024-01-01T00:00:00Z",
      rating_count: 1,
      pizzerias_rated_count: 1,
      badges: [],
    });

    const jsx = await ProfilePage({ params: { username: "mattokc35" } });
    render(jsx);

    expect(
      screen.getByRole("heading", { name: "Matt O" })
    ).toBeInTheDocument();
    expect(screen.getByText("@mattokc35")).toBeInTheDocument();
  });

  it("raises a not-found for an unknown username", async () => {
    mockGetUserProfile.mockRejectedValue(
      new Error("Request to /users/ghost failed (404): Not Found")
    );

    await expect(
      ProfilePage({ params: { username: "ghost" } })
    ).rejects.toThrow("NEXT_NOT_FOUND");
  });

  it("lets the profile owner edit their name/username", async () => {
    mockGetUserProfile.mockResolvedValue({
      username: "mattokc35",
      name: "Matt O",
      role: "user",
      created_at: "2024-01-01T00:00:00Z",
      rating_count: 0,
      pizzerias_rated_count: 0,
      badges: [],
    });
    mockUseUser.mockReturnValue({
      user: { email: "mattokc@example.com" },
      isLoading: false,
    });
    mockGetMe.mockResolvedValue({
      id: "u1",
      auth0_sub: "auth0|u1",
      username: "mattokc35",
      name: "Matt O",
      email: "mattokc@example.com",
      role: "user",
      created_at: "2024-01-01T00:00:00Z",
      updated_at: "2024-01-01T00:00:00Z",
    });
    mockUpdateMyProfile.mockResolvedValue({
      username: "mattokc35",
      name: "Matthew O",
    });

    const jsx = await ProfilePage({ params: { username: "mattokc35" } });
    render(jsx);

    await waitFor(() =>
      expect(screen.getByText("Edit profile")).toBeInTheDocument()
    );
    fireEvent.click(screen.getByText("Edit profile"));

    const nameInput = screen.getByLabelText("Name");
    fireEvent.change(nameInput, { target: { value: "Matthew O" } });
    fireEvent.click(screen.getByText("Save"));

    await waitFor(() =>
      expect(
        screen.getByRole("heading", { name: "Matthew O" })
      ).toBeInTheDocument()
    );
    expect(mockUpdateMyProfile).toHaveBeenCalledWith({
      name: "Matthew O",
      username: "mattokc35",
    });
  });

  it("shows an error when the chosen username is already taken", async () => {
    mockGetUserProfile.mockResolvedValue({
      username: "mattokc35",
      name: "Matt O",
      role: "user",
      created_at: "2024-01-01T00:00:00Z",
      rating_count: 0,
      pizzerias_rated_count: 0,
      badges: [],
    });
    mockUseUser.mockReturnValue({
      user: { email: "mattokc@example.com" },
      isLoading: false,
    });
    mockGetMe.mockResolvedValue({
      id: "u1",
      auth0_sub: "auth0|u1",
      username: "mattokc35",
      name: "Matt O",
      email: "mattokc@example.com",
      role: "user",
      created_at: "2024-01-01T00:00:00Z",
      updated_at: "2024-01-01T00:00:00Z",
    });
    mockUpdateMyProfile.mockRejectedValue(
      new Error("Request to /me failed (409): Username already taken")
    );

    const jsx = await ProfilePage({ params: { username: "mattokc35" } });
    render(jsx);

    await waitFor(() =>
      expect(screen.getByText("Edit profile")).toBeInTheDocument()
    );
    fireEvent.click(screen.getByText("Edit profile"));
    fireEvent.click(screen.getByText("Save"));

    expect(
      await screen.findByText("That username is already taken.")
    ).toBeInTheDocument();
  });
});
