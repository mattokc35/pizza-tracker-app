import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { RatingsList } from "@/components/RatingsList";

jest.mock("@auth0/nextjs-auth0/client", () => ({
  useUser: jest.fn(),
}));
jest.mock("@/lib/api", () => ({
  listSliceRatings: jest.fn(),
  flagRating: jest.fn(),
  deleteRating: jest.fn(),
  flagPhoto: jest.fn(),
  getMe: jest.fn(),
}));

import { useUser } from "@auth0/nextjs-auth0/client";
import {
  deleteRating,
  flagPhoto,
  flagRating,
  getMe,
  listSliceRatings,
} from "@/lib/api";

const mockUseUser = useUser as jest.Mock;
const mockListSliceRatings = listSliceRatings as jest.Mock;
const mockFlagRating = flagRating as jest.Mock;
const mockDeleteRating = deleteRating as jest.Mock;
const mockFlagPhoto = flagPhoto as jest.Mock;
const mockGetMe = getMe as jest.Mock;

const SAMPLE_RATING = {
  id: "r1",
  slice_id: "s1",
  user_id: "u1",
  notes: "Great crust",
  created_at: "2024-01-01T00:00:00Z",
  updated_at: "2024-01-01T00:00:00Z",
  photos: [],
};

describe("RatingsList", () => {
  beforeEach(() => {
    mockUseUser.mockReturnValue({ user: null, isLoading: false });
    mockGetMe.mockResolvedValue(null);
  });

  afterEach(() => {
    jest.resetAllMocks();
  });

  it("renders ratings and flags one after choosing a reason", async () => {
    mockListSliceRatings.mockResolvedValue({
      items: [SAMPLE_RATING],
      average_rating: 8,
    });
    mockFlagRating.mockResolvedValue({ id: "f1", status: "pending" });

    render(<RatingsList sliceId="s1" />);

    await waitFor(() =>
      expect(screen.getByText("Great crust")).toBeInTheDocument()
    );

    fireEvent.click(screen.getByRole("button", { name: /^flag$/i }));
    fireEvent.click(screen.getByRole("button", { name: /spam/i }));

    await waitFor(() =>
      expect(screen.getByText(/flagged for review/i)).toBeInTheDocument()
    );
    expect(mockFlagRating).toHaveBeenCalledWith("r1", { reason: "spam" });
  });

  it("shows a duplicate-flag message on 409", async () => {
    mockListSliceRatings.mockResolvedValue({
      items: [SAMPLE_RATING],
      average_rating: 8,
    });
    mockFlagRating.mockRejectedValue(new Error("Request failed (409): dup"));

    render(<RatingsList sliceId="s1" />);

    await waitFor(() =>
      expect(screen.getByText("Great crust")).toBeInTheDocument()
    );
    fireEvent.click(screen.getByRole("button", { name: /^flag$/i }));
    fireEvent.click(screen.getByRole("button", { name: /inappropriate/i }));

    await waitFor(() =>
      expect(
        screen.getByText(/already flagged this/i)
      ).toBeInTheDocument()
    );
  });

  it("does not show a delete action for a regular (non-moderator) user", async () => {
    mockListSliceRatings.mockResolvedValue({
      items: [SAMPLE_RATING],
      average_rating: 8,
    });

    render(<RatingsList sliceId="s1" />);

    await waitFor(() =>
      expect(screen.getByText("Great crust")).toBeInTheDocument()
    );
    expect(
      screen.queryByRole("button", { name: /delete/i })
    ).not.toBeInTheDocument();
    expect(mockDeleteRating).not.toHaveBeenCalled();
  });

  it("renders photo thumbnails with AI tags and flags a photo", async () => {
    const ratingWithPhoto = {
      ...SAMPLE_RATING,
      photos: [
        {
          id: "p1",
          rating_id: "r1",
          uploaded_by: "u1",
          status: "ready",
          moderation_status: "visible",
          width: 800,
          height: 600,
          cdn_url: "https://cdn.example.com/p1.jpg",
          tags: [
            { id: "t1", label: "burnt crust", confidence: 0.9, source: "ai" },
          ],
          created_at: "2024-01-01T00:00:00Z",
        },
      ],
    };
    mockListSliceRatings.mockResolvedValue({
      items: [ratingWithPhoto],
      average_rating: 8,
    });
    mockFlagPhoto.mockResolvedValue({ id: "pf1", status: "pending" });

    render(<RatingsList sliceId="s1" />);

    await waitFor(() =>
      expect(screen.getByAltText("Rating photo")).toBeInTheDocument()
    );
    expect(screen.getByText("burnt crust")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /flag photo/i }));
    fireEvent.click(screen.getByRole("button", { name: /spam/i }));

    await waitFor(() =>
      expect(screen.getByText("Flagged")).toBeInTheDocument()
    );
    expect(mockFlagPhoto).toHaveBeenCalledWith("p1", { reason: "spam" });
  });
});
