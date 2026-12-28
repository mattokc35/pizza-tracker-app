"use client";

import { useEffect, useState } from "react";
import Box from "@mui/material/Box";
import Stack from "@mui/material/Stack";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Typography from "@mui/material/Typography";
import Button from "@mui/material/Button";
import Chip from "@mui/material/Chip";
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
    <Stack spacing={0.5} sx={{ width: 80 }}>
      {photo.cdn_url && (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={photo.cdn_url}
          alt="Rating photo"
          style={{
            width: 80,
            height: 80,
            objectFit: "cover",
            borderRadius: 8,
            border: "1px solid var(--mui-palette-divider, #e3e6ea)",
          }}
        />
      )}
      {photo.tags.length > 0 && (
        <Box sx={{ display: "flex", flexWrap: "wrap", gap: 0.5 }}>
          {photo.tags.map((tag) => (
            <Chip key={tag.id} label={tag.label} size="small" variant="outlined" sx={{ height: 18, fontSize: 10 }} />
          ))}
        </Box>
      )}
      <Box sx={{ fontSize: 10 }}>
        {flagState === "idle" && (
          <Button
            size="small"
            color="error"
            onClick={() => setFlagState("choosing")}
            sx={{ minWidth: 0, p: 0, fontSize: 11 }}
          >
            Flag photo
          </Button>
        )}
        {flagState === "choosing" && (
          <Stack direction="row" sx={{ flexWrap: "wrap", gap: 0.5 }}>
            {FLAG_REASONS.map((r) => (
              <Button
                key={r.value}
                size="small"
                color="error"
                onClick={() => handleFlag(r.value)}
                sx={{ minWidth: 0, p: 0, fontSize: 11 }}
              >
                {r.label}
              </Button>
            ))}
          </Stack>
        )}
        {flagState === "saving" && (
          <Typography variant="caption" color="text.secondary">
            Flagging…
          </Typography>
        )}
        {flagState === "done" && (
          <Typography variant="caption" color="success.main">
            Flagged
          </Typography>
        )}
        {flagState === "duplicate" && (
          <Typography variant="caption" color="text.secondary">
            Already flagged
          </Typography>
        )}
        {flagState === "error" && (
          <Typography variant="caption" color="error">
            Could not flag photo
          </Typography>
        )}
      </Box>
    </Stack>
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
    <Card variant="outlined" component="li" sx={{ listStyle: "none" }}>
      <CardContent sx={{ "&:last-child": { pb: 2 } }}>
        <Stack spacing={1.5}>
          <Stack direction="row" sx={{ justifyContent: "space-between", alignItems: "flex-start", gap: 1.5 }}>
            <Typography variant="body2" color={rating.notes ? "text.primary" : "text.secondary"}>
              {rating.notes || "No notes"}
            </Typography>
            <Typography variant="caption" color="text.secondary" sx={{ whiteSpace: "nowrap" }}>
              {new Date(rating.created_at).toLocaleDateString()}
            </Typography>
          </Stack>

          {(rating.photos?.length ?? 0) > 0 && (
            <Stack direction="row" sx={{ flexWrap: "wrap", gap: 1 }}>
              {rating.photos.map((photo) => (
                <PhotoThumbnail key={photo.id} photo={photo} />
              ))}
            </Stack>
          )}

          <Stack direction="row" spacing={1.5} sx={{ alignItems: "center" }}>
            {flagState === "idle" && (
              <Button size="small" color="error" onClick={() => setFlagState("choosing")}>
                Flag
              </Button>
            )}
            {flagState === "choosing" && (
              <Stack direction="row" spacing={1} sx={{ alignItems: "center" }}>
                {FLAG_REASONS.map((r) => (
                  <Button
                    key={r.value}
                    size="small"
                    color="error"
                    onClick={() => handleFlag(r.value)}
                  >
                    {r.label}
                  </Button>
                ))}
              </Stack>
            )}
            {flagState === "saving" && (
              <Typography variant="caption" color="text.secondary">
                Flagging…
              </Typography>
            )}
            {flagState === "done" && (
              <Typography variant="caption" color="success.main">
                Flagged for review
              </Typography>
            )}
            {flagState === "duplicate" && (
              <Typography variant="caption" color="text.secondary">
                You already flagged this
              </Typography>
            )}
            {flagState === "error" && (
              <Typography variant="caption" color="error">
                Could not flag rating
              </Typography>
            )}

            {canModerate && (
              <Button
                size="small"
                color="error"
                onClick={handleDelete}
                disabled={deleteState === "saving"}
              >
                {deleteState === "saving" ? "Deleting…" : "Delete"}
              </Button>
            )}
            {deleteState === "error" && (
              <Typography variant="caption" color="error">
                Could not delete rating
              </Typography>
            )}
          </Stack>
        </Stack>
      </CardContent>
    </Card>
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
    return (
      <Typography variant="body2" color="text.secondary">
        Loading ratings…
      </Typography>
    );
  }
  if (ratings.length === 0) {
    return (
      <Typography variant="body2" color="text.secondary">
        No ratings yet.
      </Typography>
    );
  }

  return (
    <Stack component="ul" spacing={1.5} sx={{ p: 0, m: 0 }}>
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
    </Stack>
  );
}
