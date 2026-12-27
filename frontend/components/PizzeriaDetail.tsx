"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import Link from "next/link";
import Stack from "@mui/material/Stack";
import Box from "@mui/material/Box";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Typography from "@mui/material/Typography";
import TextField from "@mui/material/TextField";
import Button from "@mui/material/Button";
import IconButton from "@mui/material/IconButton";
import Alert from "@mui/material/Alert";
import AddIcon from "@mui/icons-material/Add";
import EditIcon from "@mui/icons-material/Edit";
import DeleteIcon from "@mui/icons-material/Delete";
import { Pizzeria, Slice, deletePizzeria, updatePizzeria } from "@/lib/api";
import { formatAverageRating } from "@/lib/format";
import { isModerator, useCurrentUser } from "@/lib/useCurrentUser";
import { SliceItem } from "./SliceItem";

/** Client wrapper for the pizzeria detail page: renders pizzeria details
 * (with moderator-gated edit/delete) and the slice list (with per-slice
 * moderator edit/delete + rating flag/delete), using local state so
 * deletes/edits reflect immediately without a full page reload. */
export function PizzeriaDetail({
  pizzeria: initialPizzeria,
  slices: initialSlices,
}: {
  pizzeria: Pizzeria;
  slices: Slice[];
}) {
  const router = useRouter();
  const { me } = useCurrentUser();
  const [pizzeria, setPizzeria] = useState(initialPizzeria);
  const [slices, setSlices] = useState(initialSlices);
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(pizzeria.name);
  const [address, setAddress] = useState(pizzeria.address ?? "");
  const [status, setStatus] = useState<"idle" | "saving" | "error">("idle");

  async function handleSave() {
    setStatus("saving");
    try {
      const updated = await updatePizzeria(pizzeria.id, { name, address });
      setPizzeria(updated);
      setStatus("idle");
      setEditing(false);
    } catch {
      setStatus("error");
    }
  }

  async function handleDelete() {
    if (
      !confirm(
        `Delete "${pizzeria.name}" and all its slices/ratings? This cannot be undone.`
      )
    ) {
      return;
    }
    setStatus("saving");
    try {
      await deletePizzeria(pizzeria.id);
      router.push("/");
    } catch {
      setStatus("error");
    }
  }

  return (
    <Stack spacing={3}>
      <Card variant="outlined">
        <CardContent>
          <Stack
            direction="row"
            sx={{ justifyContent: "space-between", alignItems: "flex-start", gap: 2 }}
          >
            <Box sx={{ flex: 1, minWidth: 0 }}>
              {editing ? (
                <Stack spacing={1.5} sx={{ maxWidth: 420 }}>
                  <TextField
                    label="Name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    size="small"
                    fullWidth
                  />
                  <TextField
                    label="Address"
                    value={address}
                    onChange={(e) => setAddress(e.target.value)}
                    placeholder="Address"
                    size="small"
                    fullWidth
                  />
                </Stack>
              ) : (
                <>
                  <Typography variant="h4" component="h1">
                    {pizzeria.name}
                  </Typography>
                  {pizzeria.address && (
                    <Typography variant="body2" color="text.secondary">
                      {pizzeria.address}
                    </Typography>
                  )}
                </>
              )}
              <Typography variant="subtitle2" sx={{ mt: 1 }}>
                Overall rating: {formatAverageRating(pizzeria.average_rating)}
              </Typography>
            </Box>
            {isModerator(me) && (
              <Stack direction="row" spacing={1}>
                {editing ? (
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
                      onClick={() => setEditing(false)}
                    >
                      Cancel
                    </Button>
                  </>
                ) : (
                  <>
                    <IconButton
                      size="small"
                      aria-label="Edit pizzeria"
                      onClick={() => setEditing(true)}
                    >
                      <EditIcon fontSize="small" />
                    </IconButton>
                    <IconButton
                      size="small"
                      aria-label="Delete pizzeria"
                      color="error"
                      onClick={handleDelete}
                      disabled={status === "saving"}
                    >
                      <DeleteIcon fontSize="small" />
                    </IconButton>
                  </>
                )}
              </Stack>
            )}
          </Stack>
          {status === "error" && (
            <Alert severity="error" sx={{ mt: 2 }}>
              Something went wrong.
            </Alert>
          )}
        </CardContent>
      </Card>

      <Box>
        <Stack
          direction="row"
          sx={{ alignItems: "center", justifyContent: "space-between", mb: 1.5 }}
        >
          <Typography variant="h6">Slices</Typography>
          <Button
            component={Link}
            href={`/pizzerias/${pizzeria.id}/slices/new`}
            size="small"
            startIcon={<AddIcon fontSize="small" />}
          >
            Add slice
          </Button>
        </Stack>
        <Stack spacing={1.5}>
          {slices.map((s) => (
            <SliceItem
              key={s.id}
              pizzeriaId={pizzeria.id}
              slice={s}
              onDeleted={(id) =>
                setSlices((prev) => prev.filter((slice) => slice.id !== id))
              }
            />
          ))}
          {slices.length === 0 && (
            <Typography variant="body2" color="text.secondary">
              No slices yet.
            </Typography>
          )}
        </Stack>
      </Box>
    </Stack>
  );
}
