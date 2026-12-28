"use client";

import { useRef, useState } from "react";
import Stack from "@mui/material/Stack";
import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";
import Slider from "@mui/material/Slider";
import TextField from "@mui/material/TextField";
import Button from "@mui/material/Button";
import Alert from "@mui/material/Alert";
import Divider from "@mui/material/Divider";
import UploadFileIcon from "@mui/icons-material/UploadFile";
import {
  ALLOWED_PHOTO_CONTENT_TYPES,
  MAX_PHOTOS_PER_RATING,
  MAX_PHOTO_SIZE_BYTES,
  RatingInput,
  completePhotoUpload,
  presignPhotoUpload,
  submitRating,
  uploadPhotoBytes,
} from "@/lib/api";

const REQUIRED_FIELDS: { key: keyof RatingInput; label: string }[] = [
  { key: "crust_flavor", label: "Crust Flavor" },
  { key: "crust_texture", label: "Crust Texture" },
  { key: "crust_consistency", label: "Crust Consistency" },
  { key: "char_bake_level", label: "Char / Bake Level" },
  { key: "chew_crispiness_balance", label: "Chew/Crispiness Balance" },
  { key: "sauce_flavor", label: "Sauce Flavor" },
  { key: "sauce_viscosity", label: "Sauce Viscosity" },
  { key: "sauce_sweetness_acidity", label: "Sauce Sweetness/Acidity" },
  { key: "sauce_amount", label: "Sauce Amount" },
  { key: "cheese_quality", label: "Cheese Quality" },
  { key: "cheese_distribution", label: "Cheese Distribution" },
  { key: "cheese_grease_level", label: "Cheese Grease Level" },
  { key: "cheese_browning", label: "Cheese Browning" },
  { key: "value", label: "Value" },
  { key: "ingredient_quality", label: "Ingredient Quality" },
  { key: "freshness", label: "Freshness" },
  { key: "slice_size", label: "Slice Size" },
  { key: "serving_temperature", label: "Serving Temperature" },
  { key: "crust_topping_ratio", label: "Crust/Topping Ratio" },
];

const OPTIONAL_FIELDS: { key: keyof RatingInput; label: string }[] = [
  { key: "reheat_quality", label: "Reheat Quality (optional)" },
  { key: "speed_of_service", label: "Speed of Service (optional)" },
];

const DEFAULT_SCORE = 5;

export function RatingForm({ sliceId }: { sliceId: string }) {
  const initial = Object.fromEntries(
    REQUIRED_FIELDS.map((f) => [f.key, DEFAULT_SCORE])
  ) as Record<string, number>;

  const [scores, setScores] = useState<Record<string, number | undefined>>(
    initial
  );
  const [notes, setNotes] = useState("");
  const [status, setStatus] = useState<"idle" | "saving" | "done" | "error">(
    "idle"
  );
  const [photoFiles, setPhotoFiles] = useState<File[]>([]);
  const [photoError, setPhotoError] = useState<string | null>(null);
  const [photoUploadStatus, setPhotoUploadStatus] = useState<
    "idle" | "uploading" | "done" | "error"
  >("idle");
  const photoInputRef = useRef<HTMLInputElement | null>(null);

  function setScore(key: string, value: number) {
    setScores((prev) => ({ ...prev, [key]: value }));
  }

  function handlePhotoChange(e: React.ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files ?? []);
    setPhotoError(null);
    if (files.length > MAX_PHOTOS_PER_RATING) {
      setPhotoError(`You can attach at most ${MAX_PHOTOS_PER_RATING} photos.`);
      setPhotoFiles([]);
      e.target.value = "";
      return;
    }
    for (const file of files) {
      if (!ALLOWED_PHOTO_CONTENT_TYPES.includes(file.type)) {
        setPhotoError(`${file.name} must be a JPEG, PNG, or WebP image.`);
        setPhotoFiles([]);
        e.target.value = "";
        return;
      }
      if (file.size > MAX_PHOTO_SIZE_BYTES) {
        setPhotoError(`${file.name} exceeds the 10MB size limit.`);
        setPhotoFiles([]);
        e.target.value = "";
        return;
      }
    }
    setPhotoFiles(files);
  }

  async function uploadPhotos(ratingId: string) {
    if (photoFiles.length === 0) return;
    setPhotoUploadStatus("uploading");
    try {
      for (const file of photoFiles) {
        const presigned = await presignPhotoUpload(ratingId, {
          content_type: file.type,
          size_bytes: file.size,
        });
        await uploadPhotoBytes(
          presigned.upload_url,
          file,
          presigned.required_headers
        );
        await completePhotoUpload(ratingId, presigned.photo_id);
      }
      setPhotoUploadStatus("done");
    } catch (err) {
      console.error(err);
      setPhotoUploadStatus("error");
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setStatus("saving");
    try {
      const rating = await submitRating(sliceId, {
        ...(scores as unknown as RatingInput),
        notes: notes || null,
      });
      setStatus("done");
      await uploadPhotos(rating.id);
    } catch (err) {
      console.error(err);
      setStatus("error");
    }
  }

  const allFields = [...REQUIRED_FIELDS, ...OPTIONAL_FIELDS];

  return (
    <Box component="form" onSubmit={handleSubmit}>
      <Stack spacing={2.5}>
        <Stack spacing={2}>
          {allFields.map(({ key, label }) => (
            <Box
              key={key}
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 2.5,
              }}
            >
              <Typography
                component="label"
                htmlFor={key}
                variant="body2"
                sx={{ width: { xs: 140, sm: 220 }, flexShrink: 0 }}
              >
                {label}
              </Typography>
              <Slider
                id={key}
                size="small"
                min={0}
                max={10}
                step={1}
                value={scores[key] ?? 0}
                onChange={(_e, value) => setScore(key, value as number)}
                valueLabelDisplay="auto"
                color="primary"
              />
              <Typography
                variant="body2"
                color="text.secondary"
                sx={{ width: 24, textAlign: "right", flexShrink: 0 }}
              >
                {scores[key] ?? "–"}
              </Typography>
            </Box>
          ))}
        </Stack>

        <Divider />

        <TextField
          id="notes"
          label="Notes"
          multiline
          minRows={3}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          fullWidth
        />

        <Box>
          <Typography
            component="label"
            htmlFor="photos"
            variant="body2"
            sx={{ display: "block", mb: 1 }}
          >
            Photos (optional, up to {MAX_PHOTOS_PER_RATING}, JPEG/PNG/WebP,
            10MB max each)
          </Typography>
          <Button
            type="button"
            variant="outlined"
            size="small"
            startIcon={<UploadFileIcon fontSize="small" />}
            onClick={() => photoInputRef.current?.click()}
          >
            Choose photos
          </Button>
          <input
            id="photos"
            ref={photoInputRef}
            type="file"
            accept={ALLOWED_PHOTO_CONTENT_TYPES.join(",")}
            multiple
            onChange={handlePhotoChange}
            style={{
              clip: "rect(0 0 0 0)",
              clipPath: "inset(50%)",
              height: 1,
              overflow: "hidden",
              position: "absolute",
              whiteSpace: "nowrap",
              width: 1,
            }}
          />
          {photoFiles.length > 0 && (
            <Typography variant="caption" color="text.secondary" sx={{ display: "block", mt: 1 }}>
              {photoFiles.length} photo{photoFiles.length > 1 ? "s" : ""}{" "}
              selected
            </Typography>
          )}
          {photoError && (
            <Typography variant="caption" color="error" sx={{ display: "block", mt: 1 }}>
              {photoError}
            </Typography>
          )}
        </Box>

        <Box>
          <Button type="submit" variant="contained" disabled={status === "saving"}>
            {status === "saving" ? "Submitting…" : "Submit Rating"}
          </Button>
        </Box>

        {status === "done" && (
          <Alert severity="success">Rating submitted!</Alert>
        )}
        {status === "error" && (
          <Alert severity="error">
            Something went wrong submitting the rating.
          </Alert>
        )}
        {photoUploadStatus === "uploading" && (
          <Alert severity="info">Uploading photos…</Alert>
        )}
        {photoUploadStatus === "done" && (
          <Alert severity="success">Photos uploaded!</Alert>
        )}
        {photoUploadStatus === "error" && (
          <Alert severity="error">
            Rating saved, but one or more photos failed to upload.
          </Alert>
        )}
      </Stack>
    </Box>
  );
}
