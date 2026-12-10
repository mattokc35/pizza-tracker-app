import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { ConciergeWidget } from "@/components/ConciergeWidget";

jest.mock("@auth0/nextjs-auth0/client", () => ({
  useUser: jest.fn(),
}));
jest.mock("@/lib/api", () => ({
  ...jest.requireActual("@/lib/api"),
  getMe: jest.fn(),
  syncProfile: jest.fn(),
  sendConciergeMessage: jest.fn(),
}));

import { useUser } from "@auth0/nextjs-auth0/client";
import { getMe, sendConciergeMessage } from "@/lib/api";

const mockUseUser = useUser as jest.Mock;
const mockGetMe = getMe as jest.Mock;
const mockSendConciergeMessage = sendConciergeMessage as jest.Mock;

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

describe("ConciergeWidget", () => {
  afterEach(() => {
    jest.resetAllMocks();
  });

  it("renders nothing for a logged-out visitor", async () => {
    mockUseUser.mockReturnValue({ user: null, isLoading: false });

    const { container } = render(<ConciergeWidget />);

    await waitFor(() => expect(container).toBeEmptyDOMElement());
    expect(mockSendConciergeMessage).not.toHaveBeenCalled();
  });

  it("opens, sends a message, and renders the reply plus result cards", async () => {
    mockUseUser.mockReturnValue({
      user: { email: "a@example.com" },
      isLoading: false,
    });
    mockGetMe.mockResolvedValue(SAMPLE_ME);
    mockSendConciergeMessage.mockResolvedValue({
      conversation_id: "conv-1",
      reply: "Here's a great thin-crust spot near Hoboken!",
      results: [
        {
          id: "p1",
          name: "Tony's Pizza",
          address: "123 Main St",
          lat: 1,
          lng: 2,
          average_rating: 8.2,
          distance_miles: 1.4,
          personalized_score: null,
          method: null,
        },
      ],
    });

    render(<ConciergeWidget />);

    await waitFor(() => expect(mockGetMe).toHaveBeenCalled());

    fireEvent.click(screen.getByLabelText(/toggle pizza concierge chat/i));

    const input = screen.getByPlaceholderText(/ask the concierge/i);
    fireEvent.change(input, {
      target: { value: "find me a thin-crust place near Hoboken with great value" },
    });
    fireEvent.click(screen.getByRole("button", { name: /send/i }));

    await waitFor(() =>
      expect(
        screen.getByText("Here's a great thin-crust spot near Hoboken!")
      ).toBeInTheDocument()
    );
    expect(screen.getByText("Tony's Pizza")).toBeInTheDocument();
    expect(mockSendConciergeMessage).toHaveBeenCalledWith(
      "find me a thin-crust place near Hoboken with great value",
      undefined
    );
  });

  it("shows a friendly message when rate limited", async () => {
    mockUseUser.mockReturnValue({
      user: { email: "a@example.com" },
      isLoading: false,
    });
    mockGetMe.mockResolvedValue(SAMPLE_ME);
    mockSendConciergeMessage.mockRejectedValue(
      new Error("Request to /concierge/messages failed (429): too many requests")
    );

    render(<ConciergeWidget />);
    await waitFor(() => expect(mockGetMe).toHaveBeenCalled());

    fireEvent.click(screen.getByLabelText(/toggle pizza concierge chat/i));
    fireEvent.change(screen.getByPlaceholderText(/ask the concierge/i), {
      target: { value: "hi there" },
    });
    fireEvent.click(screen.getByRole("button", { name: /send/i }));

    await waitFor(() =>
      expect(
        screen.getByText(/sent a lot of messages/i)
      ).toBeInTheDocument()
    );
  });
});
