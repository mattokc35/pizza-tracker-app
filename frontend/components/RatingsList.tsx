"use client";

import { useEffect, useState } from "react";
import {
  FlagReason,
  Photo,
  RatingDetail,
  deleteRating,
  flagPhoto,
  flagRating,
  listSliceRatings,
} from "@/lib/api";
import { isModerator, useCurrentUser } from "@/lib/useCurrentUser";

const FLAG_REASONS: { value: FlagReason; label: string }[] = [
  { value: "inappropriate", label: "Inappropriate" },
  { value: "spam", label: "Spam" },
  { value: "inaccurate", label: "Inaccurate" },
  { value: "other", label: "Other" },
];

function PhotoThumbnail({ photo }: { photo: Photo }) {
  const [flagState, setFlagState] = useState<
    "idle" | "choosing" | "saving" | "done" | "error" | "duplicate"
  >("idle");

  async function handleFlag(reason: FlagReason) {
    setFlagState("saving");
    try {
      await flagPhoto(photo.id, { reason });
      setFlagState("done");
    } catch (err) {
      if (err instanceof Error && err.message.includes("(409)")) {
        setFlagState("duplicate");
      } else {
        setFlagState("error");
      }
    }
  }

  return (
    <div className="space-y-1">
      {photo.cdn_url && (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={photo.cdn_url}
          alt="Rating photo"
          className="w-20 h-20 object-cover rounded border"
        />
      )}
      {photo.tags.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {photo.tags.map((tag) => (
            <span
              key={tag.id}
              className="text-[10px] bg-gray-100 text-gray-600 rounded px-1 py-0.5"
            >
              {tag.label}
            </span>
          ))}
        </div>
      )}
      <div className="text-[10px]">
        {flagState === "idle" && (
          <button
            type="button"
            onClick={() => setFlagState("choosing")}
            className="text-red-600 hover:underline"
          >
            Flag photo
          </button>
        )}
        {flagState === "choosing" && (
          <div className="flex flex-wrap gap-1">
            {FLAG_REASONS.map((r) => (
              <button
                key={r.value}
                type="button"
                onClick={() => handleFlag(r.value)}
                className="text-red-600 hover:underline"
              >
                {r.label}
              </button>
            ))}
          </div>
        )}
        {flagState === "saving" && (
          <span className="text-gray-400">Flagging…</span>
        )}
        {flagState === "done" && (
          <span className="text-green-600">Flagged</span>
        )}
        {flagState === "duplicate" && (
          <span className="text-gray-400">Already flagged</span>
        )}
        {flagState === "error" && (
          <span className="text-red-600">Could not flag photo</span>
        )}
      </div>
    </div>
  );
}

function RatingRow({
  rating,
  canModerate,
  onDeleted,
}: {
  rating: RatingDetail;
  canModerate: boolean;
  onDeleted: (id: string) => void;
}) {
  const [flagState, setFlagState] = useState<
    "idle" | "choosing" | "saving" | "done" | "error" | "duplicate"
  >("idle");
  const [deleteState, setDeleteState] = useState<
    "idle" | "saving" | "error"
  >("idle");

  async function handleFlag(reason: FlagReason) {
    setFlagState("saving");
    try {
      await flagRating(rating.id, { reason });
      setFlagState("done");
    } catch (err) {
      if (err instanceof Error && err.message.includes("(409)")) {
        setFlagState("duplicate");
      } else {
        setFlagState("error");
      }
    }
  }

  async function handleDelete() {
    setDeleteState("saving");
    try {
      await deleteRating(rating.id);
      onDeleted(rating.id);
    } catch {
      setDeleteState("error");
    }
  }

  return (
    <li className="border rounded p-3 bg-white space-y-2">
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm text-gray-700">
          {rating.notes || <span className="text-gray-400">No notes</span>}
        </p>
        <p className="text-xs text-gray-400 whitespace-nowrap">
          {new Date(rating.created_at).toLocaleDateString()}
        </p>
      </div>

      {(rating.photos?.length ?? 0) > 0 && (
        <div className="flex flex-wrap gap-2">
          {rating.photos.map((photo) => (
            <PhotoThumbnail key={photo.id} photo={photo} />
          ))}
        </div>
      )}

      <div className="flex items-center gap-3 text-xs">
        {flagState === "idle" && (
          <button
            type="button"
            onClick={() => setFlagState("choosing")}
            className="text-red-600 hover:underline"
          >
            Flag
          </button>
        )}
        {flagState === "choosing" && (
          <div className="flex items-center gap-2">
            {FLAG_REASONS.map((r) => (
              <button
                key={r.value}
                type="button"
                onClick={() => handleFlag(r.value)}
                className="text-red-600 hover:underline"
              >
                {r.label}
              </button>
            ))}
          </div>
        )}
        {flagState === "saving" && (
          <span className="text-gray-400">Flagging…</span>
        )}
        {flagState === "done" && (
          <span className="text-green-600">Flagged for review</span>
        )}
        {flagState === "duplicate" && (
          <span className="text-gray-400">You already flagged this</span>
        )}
        {flagState === "error" && (
          <span className="text-red-600">Could not flag rating</span>
        )}

        {canModerate && (
          <button
            type="button"
            onClick={handleDelete}
            disabled={deleteState === "saving"}
            className="text-red-600 hover:underline disabled:opacity-50"
          >
            {deleteState === "saving" ? "Deleting…" : "Delete"}
          </button>
        )}
        {deleteState === "error" && (
          <span className="text-red-600">Could not delete rating</span>
        )}
      </div>
    </li>
  );
}

/** Lists individual ratings for a slice with per-rating flag/delete
 * actions. Flagging is available to any logged-in user; direct delete is
 * gated to moderators/admins. */
export function RatingsList({ sliceId }: { sliceId: string }) {
  const { me } = useCurrentUser();
  const [ratings, setRatings] = useState<RatingDetail[] | null>(null);

  useEffect(() => {
    let cancelled = false;
    listSliceRatings(sliceId).then((result) => {
      if (!cancelled) setRatings(result.items);
    });
    return () => {
      cancelled = true;
    };
  }, [sliceId]);

  if (ratings === null) {
    return <p className="text-sm text-gray-500">Loading ratings…</p>;
  }
  if (ratings.length === 0) {
    return <p className="text-sm text-gray-500">No ratings yet.</p>;
  }

  return (
    <ul className="space-y-2">
      {ratings.map((rating) => (
        <RatingRow
          key={rating.id}
          rating={rating}
          canModerate={isModerator(me)}
          onDeleted={(id) =>
            setRatings((prev) => prev?.filter((r) => r.id !== id) ?? null)
          }
        />
      ))}
    </ul>
  );
}
