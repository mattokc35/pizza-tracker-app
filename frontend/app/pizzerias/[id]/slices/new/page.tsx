"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import TextField from "@mui/material/TextField";
import Button from "@mui/material/Button";
import Alert from "@mui/material/Alert";
import { createSlice } from "@/lib/api";

export default function NewSlicePage({
  params,
}: {
  params: { id: string };
}) {
  const router = useRouter();
  const [styleName, setStyleName] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await createSlice(params.id, styleName);
      // The pizzeria detail page is a Server Component; without a refresh,
      // Next.js's client-side router cache would reuse the RSC payload
      // fetched on the *previous* visit (right after creating the
      // pizzeria, before this slice existed) and show a stale "No slices
      // yet." list. router.refresh() must come *after* push so it
      // invalidates the cache entry for the page we just navigated to.
      router.push(`/pizzerias/${params.id}`);
      router.refresh();
    } catch {
      setError("Failed to add slice.");
    }
  }

  return (
    <Stack spacing={3} sx={{ maxWidth: 440 }}>
      <Typography variant="h4" component="h1">
        Add a Slice
      </Typography>
      <Stack component="form" onSubmit={handleSubmit} spacing={2.5}>
        <TextField
          id="styleName"
          label="Style Name"
          required
          value={styleName}
          onChange={(e) => setStyleName(e.target.value)}
          placeholder="e.g. Neapolitan, Sicilian, Grandma..."
          size="small"
          fullWidth
        />
        {error && <Alert severity="error">{error}</Alert>}
        <Button type="submit" variant="contained" sx={{ alignSelf: "flex-start" }}>
          Add Slice
        </Button>
      </Stack>
    </Stack>
  );
}
