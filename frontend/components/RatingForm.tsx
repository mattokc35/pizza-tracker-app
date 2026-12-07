"use client";

import { useState } from "react";
import { RatingInput, submitRating } from "@/lib/api";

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

  function setScore(key: string, value: number) {
    setScores((prev) => ({ ...prev, [key]: value }));
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setStatus("saving");
    try {
      await submitRating(sliceId, {
        ...(scores as unknown as RatingInput),
        notes: notes || null,
      });
      setStatus("done");
    } catch (err) {
      console.error(err);
      setStatus("error");
    }
  }

  const allFields = [...REQUIRED_FIELDS, ...OPTIONAL_FIELDS];

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {allFields.map(({ key, label }) => (
        <div key={key} className="flex items-center gap-3">
          <label htmlFor={key} className="w-56 text-sm">
            {label}
          </label>
          <input
            id={key}
            type="range"
            min={0}
            max={10}
            value={scores[key] ?? ""}
            onChange={(e) => setScore(key, Number(e.target.value))}
            className="flex-1"
          />
          <span className="w-6 text-sm text-right">{scores[key] ?? "–"}</span>
        </div>
      ))}

      <div>
        <label htmlFor="notes" className="block text-sm mb-1">
          Notes
        </label>
        <textarea
          id="notes"
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          className="w-full border rounded p-2 text-sm"
          rows={3}
        />
      </div>

      <button
        type="submit"
        disabled={status === "saving"}
        className="bg-blue-600 text-white px-4 py-2 rounded text-sm disabled:opacity-50"
      >
        {status === "saving" ? "Submitting…" : "Submit Rating"}
      </button>

      {status === "done" && (
        <p className="text-green-600 text-sm">Rating submitted!</p>
      )}
      {status === "error" && (
        <p className="text-red-600 text-sm">
          Something went wrong submitting the rating.
        </p>
      )}
    </form>
  );
}
