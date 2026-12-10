import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import ModerationPage from "@/app/moderation/page";

jest.mock("@auth0/nextjs-auth0/client", () => ({
  useUser: jest.fn(),
}));
jest.mock("@/lib/api", () => ({
  getMe: jest.fn(),
  listFlags: jest.fn(),
  resolveFlag: jest.fn(),
  listPhotoFlags: jest.fn(),
  resolvePhotoFlag: jest.fn(),
  syncProfile: jest.fn(),
}));

import { useUser } from "@auth0/nextjs-auth0/client";
import {
  getMe,
  listFlags,
  listPhotoFlags,
  resolveFlag,
  resolvePhotoFlag,
} from "@/lib/api";

const mockUseUser = useUser as jest.Mock;
const mockGetMe = getMe as jest.Mock;
const mockListFlags = listFlags as jest.Mock;
const mockResolveFlag = resolveFlag as jest.Mock;
const mockListPhotoFlags = listPhotoFlags as jest.Mock;
const mockResolvePhotoFlag = resolvePhotoFlag as jest.Mock;

const SAMPLE_FLAG = {
  id: "f1",
  rating_id: "r1",
  flagged_by: "u1",
  reason: "spam",
  status: "pending",
  notes: null,
  created_at: "2024-01-01T00:00:00Z",
  resolved_at: null,
  resolved_by: null,
  rating: {
    id: "r1",
    slice_id: "s1",
    user_id: "u2",
    notes: "tastes off",
    created_at: "2024-01-01T00:00:00Z",
    updated_at: "2024-01-01T00:00:00Z",
  },
};

describe("ModerationPage", () => {
  afterEach(() => {
    jest.resetAllMocks();
  });

  it("denies access to a logged-in regular user", async () => {
    mockUseUser.mockReturnValue({
      user: { email: "a@example.com" },
      isLoading: false,
    });
    mockGetMe.mockResolvedValue({
      id: "u1",
      username: "regular",
      role: "user",
      auth0_sub: "auth0|u1",
      email: "a@example.com",
      created_at: "2024-01-01T00:00:00Z",
      updated_at: "2024-01-01T00:00:00Z",
    });

    render(<ModerationPage />);

    await waitFor(() =>
      expect(screen.getByText(/need moderator or admin access/i)).toBeInTheDocument()
    );
    expect(mockListFlags).not.toHaveBeenCalled();
  });

  it("shows the flag queue and resolves a flag for a moderator", async () => {
    mockUseUser.mockReturnValue({
      user: { email: "mod@example.com" },
      isLoading: false,
    });
    mockGetMe.mockResolvedValue({
      id: "u2",
      username: "mod_user",
      role: "moderator",
      auth0_sub: "auth0|u2",
      email: "mod@example.com",
      created_at: "2024-01-01T00:00:00Z",
      updated_at: "2024-01-01T00:00:00Z",
    });
    mockListFlags.mockResolvedValue({ items: [SAMPLE_FLAG], total: 1 });
    mockResolveFlag.mockResolvedValue({ id: "a1" });

    render(<ModerationPage />);

    await waitFor(() =>
      expect(
        screen.getByText((_, element) =>
          element?.textContent === "Rating notes: tastes off"
        )
      ).toBeInTheDocument()
    );

    fireEvent.click(screen.getByRole("button", { name: "Dismiss" }));

    await waitFor(() =>
      expect(mockResolveFlag).toHaveBeenCalledWith("f1", "dismiss")
    );
    await waitFor(() =>
      expect(screen.getByText(/no flags here/i)).toBeInTheDocument()
    );
  });

  it("shows the photo flag queue and resolves a photo flag for a moderator", async () => {
    mockUseUser.mockReturnValue({
      user: { email: "mod@example.com" },
      isLoading: false,
    });
    mockGetMe.mockResolvedValue({
      id: "u2",
      username: "mod_user",
      role: "moderator",
      auth0_sub: "auth0|u2",
      email: "mod@example.com",
      created_at: "2024-01-01T00:00:00Z",
      updated_at: "2024-01-01T00:00:00Z",
    });
    mockListFlags.mockResolvedValue({ items: [], total: 0 });
    const samplePhotoFlag = {
      id: "pf1",
      photo_id: "p1",
      flagged_by: "u1",
      reason: "inappropriate",
      status: "pending",
      notes: null,
      created_at: "2024-01-01T00:00:00Z",
      resolved_at: null,
      resolved_by: null,
      photo: {
        id: "p1",
        rating_id: "r1",
        uploaded_by: "u3",
        status: "ready",
        moderation_status: "visible",
        width: 800,
        height: 600,
        cdn_url: "https://cdn.example.com/p1.jpg",
        tags: [],
        created_at: "2024-01-01T00:00:00Z",
      },
    };
    mockListPhotoFlags.mockResolvedValue({ items: [samplePhotoFlag], total: 1 });
    mockResolvePhotoFlag.mockResolvedValue({ id: "a2" });

    render(<ModerationPage />);

    await waitFor(() => expect(mockListFlags).toHaveBeenCalled());

    fireEvent.click(screen.getByRole("button", { name: "Photos" }));

    await waitFor(() =>
      expect(screen.getByAltText("Flagged photo")).toBeInTheDocument()
    );

    fireEvent.click(screen.getByRole("button", { name: /remove photo/i }));

    await waitFor(() =>
      expect(mockResolvePhotoFlag).toHaveBeenCalledWith("pf1", "remove_photo")
    );
    await waitFor(() =>
      expect(screen.getByText(/no flags here/i)).toBeInTheDocument()
    );
  });
});
