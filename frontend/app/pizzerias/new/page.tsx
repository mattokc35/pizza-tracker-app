"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import TextField from "@mui/material/TextField";
import Button from "@mui/material/Button";
import Alert from "@mui/material/Alert";
import { createPizzeria } from "@/lib/api";

export default function NewPizzeriaPage() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [address, setAddress] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const pizzeria = await createPizzeria({
        name,
        address: address || undefined,
      });
      router.push(`/pizzerias/${pizzeria.id}`);
    } catch {
      setError("Failed to create pizzeria.");
    }
  }

  return (
    <Stack spacing={3} sx={{ maxWidth: 440 }}>
      <Typography variant="h4" component="h1">
        Add a Pizzeria
      </Typography>
      <Stack component="form" onSubmit={handleSubmit} spacing={2.5}>
        <TextField
          id="name"
          label="Name"
          required
          value={name}
          onChange={(e) => setName(e.target.value)}
          size="small"
          fullWidth
        />
        <TextField
          id="address"
          label="Address"
          value={address}
          onChange={(e) => setAddress(e.target.value)}
          size="small"
          fullWidth
        />
        {error && <Alert severity="error">{error}</Alert>}
        <Button type="submit" variant="contained" sx={{ alignSelf: "flex-start" }}>
          Create Pizzeria
        </Button>
      </Stack>
    </Stack>
  );
}
