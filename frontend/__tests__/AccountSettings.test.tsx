import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { AccountSettings } from "@/components/AccountSettings";

jest.mock("@/lib/api", () => ({
  deleteMyAccount: jest.fn(),
  downloadMyDataExport: jest.fn(),
}));

import { deleteMyAccount, downloadMyDataExport } from "@/lib/api";

const mockDeleteMyAccount = deleteMyAccount as jest.Mock;
const mockDownloadMyDataExport = downloadMyDataExport as jest.Mock;

describe("AccountSettings", () => {
  afterEach(() => {
    jest.resetAllMocks();
  });

  it("downloads a data export when the export button is clicked", async () => {
    mockDownloadMyDataExport.mockResolvedValue(undefined);

    render(<AccountSettings />);
    fireEvent.click(screen.getByRole("button", { name: /export my data/i }));

    await waitFor(() => expect(mockDownloadMyDataExport).toHaveBeenCalledTimes(1));
  });

  it("requires a confirmation step before deleting the account", async () => {
    mockDeleteMyAccount.mockResolvedValue(undefined);

    render(<AccountSettings />);
    fireEvent.click(screen.getByRole("button", { name: /delete my account/i }));

    expect(mockDeleteMyAccount).not.toHaveBeenCalled();
    expect(screen.getByText(/can't be undone/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /yes, delete my account/i }));

    await waitFor(() =>
      expect(screen.getByText(/your account has been deleted/i)).toBeInTheDocument()
    );
    expect(mockDeleteMyAccount).toHaveBeenCalledTimes(1);
  });

  it("can cancel out of the delete confirmation", () => {
    render(<AccountSettings />);
    fireEvent.click(screen.getByRole("button", { name: /delete my account/i }));
    fireEvent.click(screen.getByRole("button", { name: /cancel/i }));

    expect(screen.queryByText(/can't be undone/i)).not.toBeInTheDocument();
    expect(mockDeleteMyAccount).not.toHaveBeenCalled();
  });
});
