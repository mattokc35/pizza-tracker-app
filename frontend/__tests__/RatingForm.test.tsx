import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { RatingForm } from "@/components/RatingForm";

jest.mock("@/lib/api", () => {
  const actual = jest.requireActual("@/lib/api");
  return {
    ...actual,
    submitRating: jest.fn(),
    presignPhotoUpload: jest.fn(),
    uploadPhotoBytes: jest.fn(),
    completePhotoUpload: jest.fn(),
  };
});

import {
  completePhotoUpload,
  presignPhotoUpload,
  submitRating,
  uploadPhotoBytes,
} from "@/lib/api";

const mockSubmitRating = submitRating as jest.Mock;
const mockPresignPhotoUpload = presignPhotoUpload as jest.Mock;
const mockUploadPhotoBytes = uploadPhotoBytes as jest.Mock;
const mockCompletePhotoUpload = completePhotoUpload as jest.Mock;

function makeFile(name: string, type: string, size: number) {
  const file = new File(["x".repeat(size)], name, { type });
  return file;
}

describe("RatingForm", () => {
  afterEach(() => {
    jest.resetAllMocks();
  });

  it("submits a rating and uploads an attached photo", async () => {
    mockSubmitRating.mockResolvedValue({ id: "r1", slice_id: "s1" });
    mockPresignPhotoUpload.mockResolvedValue({
      photo_id: "p1",
      upload_url: "/dev/stub-storage/p1",
      required_headers: {},
    });
    mockUploadPhotoBytes.mockResolvedValue(undefined);
    mockCompletePhotoUpload.mockResolvedValue({ id: "p1", status: "ready" });

    render(<RatingForm sliceId="s1" />);

    const file = makeFile("crust.jpg", "image/jpeg", 1024);
    const input = screen.getByLabelText(/photos \(optional/i);
    fireEvent.change(input, { target: { files: [file] } });

    fireEvent.click(screen.getByRole("button", { name: /submit rating/i }));

    await waitFor(() =>
      expect(screen.getByText(/rating submitted/i)).toBeInTheDocument()
    );
    await waitFor(() =>
      expect(screen.getByText(/photos uploaded/i)).toBeInTheDocument()
    );

    expect(mockPresignPhotoUpload).toHaveBeenCalledWith("r1", {
      content_type: "image/jpeg",
      size_bytes: 1024,
    });
    expect(mockUploadPhotoBytes).toHaveBeenCalledWith(
      "/dev/stub-storage/p1",
      file,
      {}
    );
    expect(mockCompletePhotoUpload).toHaveBeenCalledWith("r1", "p1");
  });

  it("rejects a disallowed file type before submitting", async () => {
    render(<RatingForm sliceId="s1" />);

    const file = makeFile("crust.gif", "image/gif", 1024);
    const input = screen.getByLabelText(/photos \(optional/i);
    fireEvent.change(input, { target: { files: [file] } });

    await waitFor(() =>
      expect(
        screen.getByText(/must be a JPEG, PNG, or WebP image/i)
      ).toBeInTheDocument()
    );

    fireEvent.click(screen.getByRole("button", { name: /submit rating/i }));

    await waitFor(() => expect(mockSubmitRating).toHaveBeenCalled());
    expect(mockPresignPhotoUpload).not.toHaveBeenCalled();
  });

  it("rejects more than the max number of photos", async () => {
    render(<RatingForm sliceId="s1" />);

    const files = Array.from({ length: 6 }, (_, i) =>
      makeFile(`crust${i}.jpg`, "image/jpeg", 1024)
    );
    const input = screen.getByLabelText(/photos \(optional/i);
    fireEvent.change(input, { target: { files } });

    await waitFor(() =>
      expect(
        screen.getByText(/at most 5 photos/i)
      ).toBeInTheDocument()
    );
  });
});
