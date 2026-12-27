"use client";

import { useState } from "react";
import Link from "next/link";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Stack from "@mui/material/Stack";
import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";
import TextField from "@mui/material/TextField";
import Button from "@mui/material/Button";
import Alert from "@mui/material/Alert";
import { Slice, deleteSlice, updateSlice } from "@/lib/api";
import { formatAverageRating } from "@/lib/format";
import { isModerator, useCurrentUser } from "@/lib/useCurrentUser";
import { RatingsList } from "./RatingsList";

export function SliceItem({
  pizzeriaId,
  slice,
  onDeleted,
}: {
  pizzeriaId: string;
  slice: Slice;
  onDeleted: (id: string) => void;
}) {
  const { me } = useCurrentUser();
  const [showRatings, setShowRatings] = useState(false);
  const [editing, setEditing] = useState(false);
  const [styleName, setStyleName] = useState(slice.style_name);
  const [status, setStatus] = useState<"idle" | "saving" | "error">("idle");

  async function handleSave() {
    setStatus("saving");
    try {
      await updateSlice(pizzeriaId, slice.id, { style_name: styleName });
      setStatus("idle");
      setEditing(false);
    } catch {
      setStatus("error");
    }
  }

  async function handleDelete() {
    if (!confirm(`Delete slice "${slice.style_name}" and all its ratings?`)) {
      return;
    }
    setStatus("saving");
    try {
      await deleteSlice(pizzeriaId, slice.id);
      onDeleted(slice.id);
    } catch {
      setStatus("error");
    }
  }

  return (
    <Card variant="outlined" component="li" sx={{ listStyle: "none" }}>
      <CardContent sx={{ "&:last-child": { pb: 2 } }}>
        <Stack
          direction="row"
          sx={{
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: 1,
          }}
        >
          <Box>
            {editing ? (
              <TextField
                value={styleName}
                onChange={(e) => setStyleName(e.target.value)}
                size="small"
              />
            ) : (
              <Typography sx={{ fontWeight: 600 }}>{slice.style_name}</Typography>
            )}
            <Typography variant="body2" color="text.secondary">
              {formatAverageRating(slice.average_rating)}
            </Typography>
          </Box>
          <Stack direction="row" spacing={2} sx={{ alignItems: "center" }}>
            <Button size="small" onClick={() => setShowRatings((v) => !v)}>
              {showRatings ? "Hide ratings" : "Show ratings"}
            </Button>
            <Button size="small" component={Link} href={`/slices/${slice.id}/rate`}>
              Rate this slice
            </Button>
            {isModerator(me) && !editing && (
              <>
                <Button size="small" onClick={() => setEditing(true)}>
                  Edit
                </Button>
                <Button
                  size="small"
                  color="error"
                  onClick={handleDelete}
                  disabled={status === "saving"}
                >
                  Delete
                </Button>
              </>
            )}
            {editing && (
              <>
                <Button
                  size="small"
                  color="success"
                  onClick={handleSave}
                  disabled={status === "saving"}
                >
                  Save
                </Button>
                <Button
                  size="small"
                  color="inherit"
                  onClick={() => {
                    setEditing(false);
                    setStyleName(slice.style_name);
                  }}
                >
                  Cancel
                </Button>
              </>
            )}
          </Stack>
        </Stack>
        {status === "error" && (
          <Alert severity="error" sx={{ mt: 1.5 }}>
            Something went wrong.
          </Alert>
        )}
        {showRatings && (
          <Box sx={{ mt: 2 }}>
            <RatingsList sliceId={slice.id} />
          </Box>
        )}
      </CardContent>
    </Card>
  );
}
