import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { RatingsList } from "@/components/RatingsList";

jest.mock("@auth0/nextjs-auth0/client", () => ({
  useUser: jest.fn(),
}));
jest.mock("@/lib/api", () => ({
  listSliceRatings: jest.fn(),
  flagRating: jest.fn(),
  deleteRating: jest.fn(),
  getMe: jest.fn(),
}));

import { useUser } from "@auth0/nextjs-auth0/client";
import { deleteRating, flagRating, getMe, listSliceRatings } from "@/lib/api";

const mockUseUser = useUser as jest.Mock;
const mockListSliceRatings = listSliceRatings as jest.Mock;
const mockFlagRating = flagRating as jest.Mock;
const mockDeleteRating = deleteRating as jest.Mock;
const mockGetMe = getMe as jest.Mock;

const SAMPLE_RATING = {
  id: "r1",
  slice_id: "s1",
  user_id: "u1",
  notes: "Great crust",
  created_at: "2024-01-01T00:00:00Z",
  updated_at: "2024-01-01T00:00:00Z",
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
});
