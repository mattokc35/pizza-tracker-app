import { render, screen, waitFor } from "@testing-library/react";

import { NavAuth } from "@/components/NavAuth";

jest.mock("@auth0/nextjs-auth0/client", () => ({
  useUser: jest.fn(),
}));
jest.mock("@/lib/api", () => ({
  getMe: jest.fn(),
  syncProfile: jest.fn().mockResolvedValue(undefined),
}));

import { useUser } from "@auth0/nextjs-auth0/client";
import { getMe } from "@/lib/api";

const mockUseUser = useUser as jest.Mock;
const mockGetMe = getMe as jest.Mock;

describe("NavAuth", () => {
  afterEach(() => {
    jest.resetAllMocks();
  });

  it("shows a log in link when logged out", () => {
    mockUseUser.mockReturnValue({ user: null, isLoading: false });
    mockGetMe.mockResolvedValue(null);

    render(<NavAuth />);

    expect(screen.getByRole("link", { name: /log in/i })).toBeInTheDocument();
  });

  it("shows a profile link but no moderation link for a regular user", async () => {
    mockUseUser.mockReturnValue({
      user: { email: "a@example.com" },
      isLoading: false,
    });
    mockGetMe.mockResolvedValue({
      id: "u1",
      auth0_sub: "auth0|u1",
      username: "pizza_fan",
      email: "a@example.com",
      role: "user",
      created_at: "2024-01-01T00:00:00Z",
      updated_at: "2024-01-01T00:00:00Z",
    });

    render(<NavAuth />);

    await waitFor(() =>
      expect(
        screen.getByRole("link", { name: /my profile/i })
      ).toBeInTheDocument()
    );
    expect(screen.getByRole("link", { name: /my profile/i })).toHaveAttribute(
      "href",
      "/profile/pizza_fan"
    );
    expect(
      screen.queryByRole("link", { name: /moderation/i })
    ).not.toBeInTheDocument();
  });

  it("shows a moderation link for a moderator", async () => {
    mockUseUser.mockReturnValue({
      user: { email: "mod@example.com" },
      isLoading: false,
    });
    mockGetMe.mockResolvedValue({
      id: "u2",
      auth0_sub: "auth0|u2",
      username: "mod_user",
      email: "mod@example.com",
      role: "moderator",
      created_at: "2024-01-01T00:00:00Z",
      updated_at: "2024-01-01T00:00:00Z",
    });

    render(<NavAuth />);

    await waitFor(() =>
      expect(
        screen.getByRole("link", { name: /moderation/i })
      ).toBeInTheDocument()
    );
  });
});
